from __future__ import annotations

import csv
import io
from collections.abc import Sequence
from typing import ClassVar

import httpx

from ..models import IndicatorMetadata, Observation, ObservationResult
from .faostat_auth import FaostatTokenProvider


class FaostatAdapter:
    source_id = "faostat"
    base_url = "https://faostatservices.fao.org/api/v1"
    country_codes: ClassVar[dict[str, str]] = {"KEN": "114", "UGA": "226"}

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

    async def get_metadata(self, series_code: str) -> IndicatorMetadata:
        dataset, item, element = self.split_series_code(series_code)
        return IndicatorMetadata(
            series_ref=f"{self.source_id}:{series_code}",
            source_id=self.source_id,
            series_code=series_code,
            name=f"FAOSTAT {dataset}: item {item}, element {element}",
            description=(
                "A source-qualified FAOSTAT series. Item and element labels are preserved "
                "in each returned observation."
            ),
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
        unsupported = [code for code in country_codes if code.upper() not in self.country_codes]
        if unsupported:
            raise ValueError(
                "FAOSTAT ISO3-to-area resolution is not yet available for: "
                + ", ".join(unsupported)
            )
        areas = [self.country_codes[code.upper()] for code in country_codes]
        if start_year is None and end_year is None:
            raise ValueError("FAOSTAT queries require a start_year or end_year to bound results.")
        first = start_year if start_year is not None else end_year
        last = end_year if end_year is not None else start_year
        years = list(range(int(first), int(last) + 1))
        token = await self._tokens.get_token()
        params = {
            "area": ",".join(areas),
            "area_cs": "ISO3",
            "element": element,
            "item": item,
            "item_cs": "FAO",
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
        for row in rows:
            raw_value = row.get("Value", "")
            try:
                value = float(raw_value)
            except ValueError:
                value = None
            iso3 = row.get("Area Code (ISO3)") or None
            year = row.get("Year", "")
            series_name = f"{row.get('Item', item)} — {row.get('Element', element)}"
            flags = [row["Flag"]] if row.get("Flag") else []
            observations.append(
                Observation(
                    source_id=self.source_id,
                    dataset=dataset,
                    series_code=series_code,
                    series_name=series_name,
                    geo_code_source=row.get("Area Code", ""),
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
