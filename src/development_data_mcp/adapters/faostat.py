from __future__ import annotations

import asyncio
import csv
import io
from collections.abc import Sequence
from typing import Any, ClassVar

import httpx

from ..models import IndicatorMetadata, Observation, ObservationResult
from ..relevance import normalize
from .faostat_auth import FaostatTokenProvider


class FaostatAdapter:
    source_id = "faostat"
    base_url = "https://faostatservices.fao.org/api/v1"
    _definition_cache: ClassVar[dict[tuple[str, str], list[dict[str, Any]]]] = {}

    def __init__(
        self,
        token_provider: FaostatTokenProvider | None = None,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._client = client
        self._tokens = token_provider or FaostatTokenProvider(client=client)

    @staticmethod
    def split_series_code(series_code: str) -> tuple[str, str, str]:
        parts = series_code.split("/")
        if len(parts) != 3 or not all(parts):
            raise ValueError("FAOSTAT series codes must use DATASET/ITEM/ELEMENT format.")
        return parts[0], parts[1], parts[2]

    @staticmethod
    def request_element_code(element: str) -> str:
        """Translate published FAOSTAT 5xxx element codes to API filter codes."""
        if element.isdigit() and 5000 <= int(element) < 6000:
            return str(int(element) - 3000)
        return element

    async def get_domains(self) -> list[dict[str, Any]]:
        return await self._get_json_data("groupsanddomains")

    async def get_dimension(self, dataset: str, dimension: str) -> list[dict[str, Any]]:
        key = (dataset.upper(), dimension.casefold())
        if key not in self._definition_cache:
            self._definition_cache[key] = await self._get_json_data(
                f"definitions/domain/{key[0]}/{key[1]}"
            )
        return self._definition_cache[key]

    async def search_dimension(
        self, dataset: str, dimension: str, query: str, limit: int = 20
    ) -> list[dict[str, Any]]:
        terms = [term.casefold() for term in query.split() if term.strip()]
        rows = await self.get_dimension(dataset, dimension)
        matches: list[tuple[int, list[str], dict[str, Any]]] = []
        phrase = normalize(query)
        for row in rows:
            values = [normalize(str(value)) for value in row.values()]
            text = " ".join(values)
            term_hits = sum(term in text for term in terms)
            score = term_hits
            reasons = [f"terms:{term_hits}"] if term_hits else []
            if not terms or score:
                if phrase in values:
                    score += 100
                    reasons.append("exact_value")
                elif any(value.startswith(phrase) for value in values):
                    score += 50
                    reasons.append("value_starts_with_phrase")
                ranked_row = dict(row)
                ranked_row["match_score"] = score
                ranked_row["match_reason"] = reasons
                matches.append((score, reasons, ranked_row))
        matches.sort(key=lambda item: (-item[0], str(item[2])))
        return [row for _, _, row in matches[: max(1, min(limit, 10000))]]

    async def _get_json_data(self, path: str) -> list[dict[str, Any]]:
        token = await self._tokens.get_token()
        owns_client = self._client is None
        client = self._client or httpx.AsyncClient(timeout=90)
        try:
            response = await client.get(
                f"{self.base_url}/en/{path}",
                headers={"Authorization": f"Bearer {token}"},
            )
            response.raise_for_status()
            return response.json().get("data", [])
        finally:
            if owns_client:
                await client.aclose()

    async def get_metadata(self, series_code: str) -> IndicatorMetadata:
        dataset, item, element = self.split_series_code(series_code)
        item_rows, element_rows, domains = await asyncio.gather(
            self.get_dimension(dataset, "item"),
            self.get_dimension(dataset, "element"),
            self.get_domains(),
        )
        published_element = (
            str(int(element) + 3000)
            if element.isdigit() and 2000 <= int(element) < 3000
            else element
        )
        item_row = next((row for row in item_rows if str(row.get("Item Code")) == item), {})
        element_row = next(
            (row for row in element_rows if str(row.get("Element Code")) == published_element), {}
        )
        domain_row = next((row for row in domains if row.get("domain_code") == dataset), {})
        item_name = item_row.get("Item") or f"item {item}"
        element_name = element_row.get("Element") or f"element {element}"
        return IndicatorMetadata(
            series_ref=f"{self.source_id}:{series_code}",
            source_id=self.source_id,
            series_code=series_code,
            name=f"{item_name} — {element_name}",
            description=item_row.get("Description")
            or element_row.get("Description")
            or domain_row.get("domain_name"),
            unit=element_row.get("Unit"),
            available_dimensions=["area", "item", "element", "year"],
            source_url=f"https://www.fao.org/faostat/en/#data/{dataset}",
            source_organization="Food and Agriculture Organization of the United Nations",
        )

    async def get_observations(
        self,
        series_code: str,
        country_codes: Sequence[str],
        start_year: int | None = None,
        end_year: int | None = None,
        latest_only: bool = False,
    ) -> ObservationResult:
        dataset, item, element = self.split_series_code(series_code)
        metadata = await self.get_metadata(series_code)
        area_rows = await self.get_dimension(dataset, "area")
        country_map = {
            row.get("ISO3 Code", "").upper(): row.get("Country Code", "")
            for row in area_rows
            if row.get("ISO3 Code") and row.get("Country Code")
        }
        unsupported = [code for code in country_codes if code.upper() not in country_map]
        if unsupported:
            raise ValueError(
                "FAOSTAT ISO3-to-area resolution is not yet available for: "
                + ", ".join(unsupported)
            )
        areas = [country_map[code.upper()] for code in country_codes]
        if start_year is None and end_year is None:
            raise ValueError("FAOSTAT queries require a start_year or end_year to bound results.")
        first = start_year if start_year is not None else end_year
        last = end_year if end_year is not None else start_year
        years = list(range(int(first), int(last) + 1))
        token = await self._tokens.get_token()
        params = {
            "area": ",".join(areas),
            "element": self.request_element_code(element),
            "item": item,
            "year": ",".join(str(year) for year in years),
            "show_codes": "true",
            "show_unit": "true",
            "show_flags": "true",
            "show_notes": "true",
            "null_values": "false",
            "datasource": "PRODUCTION",
            "output_type": "csv",
        }
        owns_client = self._client is None
        client = self._client or httpx.AsyncClient(timeout=90)
        try:
            response = await client.get(
                f"{self.base_url}/en/data/{dataset}",
                params=params,
                headers={"Authorization": f"Bearer {token}"},
            )
            response.raise_for_status()
            rows = list(csv.DictReader(io.StringIO(response.text)))
        finally:
            if owns_client:
                await client.aclose()

        if latest_only:
            latest: dict[str, dict[str, str]] = {}
            for row in sorted(rows, key=lambda entry: entry.get("Year", ""), reverse=True):
                latest.setdefault(row.get("Area Code (ISO3)") or row.get("Area", ""), row)
            rows = list(latest.values())

        observations = []
        iso3_by_area = {area: iso3 for iso3, area in country_map.items()}
        for row in rows:
            raw_value = row.get("Value", "")
            try:
                value = float(raw_value)
            except ValueError:
                value = None
            source_area_code = row.get("Area Code", "")
            iso3 = row.get("Area Code (ISO3)") or iso3_by_area.get(source_area_code)
            year = row.get("Year", "")
            series_name = f"{row.get('Item', item)} — {row.get('Element', element)}"
            flags = [row["Flag"]] if row.get("Flag") else []
            observations.append(
                Observation(
                    source_id=self.source_id,
                    dataset=dataset,
                    series_code=series_code,
                    series_name=series_name,
                    geo_code_source=source_area_code,
                    geo_iso3=iso3,
                    geo_name=row.get("Area") or iso3 or "",
                    time_period=year,
                    value=value,
                    value_display=raw_value or None,
                    unit=row.get("Unit") or None,
                    estimate_type="reported",
                    status_flags=flags,
                    canonical_url=metadata.source_url,
                    citation=f"FAOSTAT, {series_name}, {row.get('Area') or iso3}, {year}.",
                    original=row,
                )
            )
        warnings = []
        if not observations:
            warnings.append("The official FAOSTAT API returned no observations for this query.")
        return ObservationResult(
            metadata=metadata,
            observations=observations,
            warnings=warnings,
            query={
                "country_codes": [code.upper() for code in country_codes],
                "start_year": start_year,
                "end_year": end_year,
                "latest_only": latest_only,
            },
        )
