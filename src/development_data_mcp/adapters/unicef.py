from __future__ import annotations

import csv
import io
from collections.abc import Sequence

import httpx

from ..models import IndicatorMetadata, Observation, ObservationResult


class UnicefSdmxAdapter:
    source_id = "unicef"
    dataset = "UNICEF Data Warehouse"
    base_url = "https://sdmx.data.unicef.org/ws/public/sdmxapi/rest"

    def __init__(self, client: httpx.AsyncClient | None = None) -> None:
        self._client = client
        self._dimension_cache: dict[str, list[str]] = {}

    async def _get_json(self, path: str, params: dict[str, str] | None = None) -> dict:
        owns_client = self._client is None
        client = self._client or httpx.AsyncClient(timeout=90)
        try:
            response = await client.get(f"{self.base_url}/{path}", params=params)
            response.raise_for_status()
            return response.json()
        finally:
            if owns_client:
                await client.aclose()

    async def get_dimensions(self, flow: str) -> list[str]:
        if flow in self._dimension_cache:
            return self._dimension_cache[flow]
        payload = await self._get_json(
            f"dataflow/UNICEF/{flow}/latest",
            {"format": "sdmx-json", "references": "all"},
        )
        structures = payload.get("data", {}).get("dataStructures", [])
        if not structures:
            raise ValueError(f"UNICEF dataflow not found: {flow}")
        dimensions = structures[0]["dataStructureComponents"]["dimensionList"]["dimensions"]
        ordered = [item["id"] for item in sorted(dimensions, key=lambda item: item["position"])]
        self._dimension_cache[flow] = ordered
        return ordered

    async def search_indicators(self, query: str, limit: int = 10) -> list[IndicatorMetadata]:
        payload = await self._get_json(
            "codelist/UNICEF/CL_UNICEF_INDICATOR/latest", {"format": "sdmx-json"}
        )
        codelists = payload.get("data", {}).get("codelists", [])
        codes = codelists[0].get("codes", []) if codelists else []
        terms = [term.casefold() for term in query.split() if term.strip()]

        def score(item: dict) -> int:
            text = f"{item.get('name', '')} {item.get('description', '')}".casefold()
            return sum(term in text for term in terms)

        matches = sorted(
            (item for item in codes if score(item)),
            key=lambda item: (-score(item), item.get("name", "")),
        )[: max(1, min(limit, 50))]
        results = []
        for item in matches:
            # UNICEF's parent topic usually matches the corresponding dataflow ID
            # (for example NUTRITION). The reference is validated when queried.
            flow = item.get("parent") or "UNKNOWN"
            code = item["id"]
            results.append(
                IndicatorMetadata(
                    series_ref=f"{self.source_id}:{flow}/{code}",
                    source_id=self.source_id,
                    series_code=f"{flow}/{code}",
                    name=item.get("name") or code,
                    description=item.get("description") or item.get("name"),
                    topics=[flow.casefold()],
                    available_dimensions=[],
                    source_url="https://sdmx.data.unicef.org/databrowser/",
                    source_organization="UNICEF",
                )
            )
        return results

    @staticmethod
    def split_series_code(series_code: str) -> tuple[str, str]:
        flow, separator, indicator = series_code.partition("/")
        if not separator or not flow or not indicator:
            raise ValueError("UNICEF series codes must use DATAFLOW/INDICATOR format.")
        return flow, indicator

    async def get_metadata(self, series_code: str) -> IndicatorMetadata:
        flow, indicator = self.split_series_code(series_code)
        # The complete structure response is intentionally avoided during ordinary
        # observation calls; it can exceed a megabyte. Curated names in the local
        # registry enrich common indicators while unknown codes remain queryable.
        return IndicatorMetadata(
            series_ref=f"{self.source_id}:{series_code}",
            source_id=self.source_id,
            series_code=series_code,
            name=indicator.replace("_", " ").title(),
            description=f"UNICEF indicator {indicator} in the {flow} dataflow.",
            available_dimensions=[item.casefold() for item in await self.get_dimensions(flow)],
            source_url="https://data.unicef.org/resources/resource-type/datasets/",
            source_organization="UNICEF",
        )

    async def get_observations(
        self,
        series_code: str,
        country_codes: Sequence[str],
        start_year: int | None = None,
        end_year: int | None = None,
        latest_only: bool = False,
    ) -> ObservationResult:
        flow, indicator = self.split_series_code(series_code)
        metadata = await self.get_metadata(series_code)
        country_key = "+".join(code.upper() for code in country_codes)
        dimensions = await self.get_dimensions(flow)
        selections = {
            "REF_AREA": country_key,
            "INDICATOR": indicator,
        }
        key = ".".join(selections.get(dimension, "_T") for dimension in dimensions)
        params: dict[str, str] = {"format": "csvfile"}
        if start_year is not None:
            params["startPeriod"] = str(start_year)
        if end_year is not None:
            params["endPeriod"] = str(end_year)

        owns_client = self._client is None
        client = self._client or httpx.AsyncClient(timeout=90)
        try:
            response = await client.get(
                f"{self.base_url}/data/UNICEF,{flow},1.0/{key}", params=params
            )
            response.raise_for_status()
            rows = list(csv.DictReader(io.StringIO(response.text)))
        finally:
            if owns_client:
                await client.aclose()

        if latest_only:
            latest: dict[str, dict[str, str]] = {}
            for row in sorted(rows, key=lambda item: item.get("TIME_PERIOD", ""), reverse=True):
                latest.setdefault(row.get("REF_AREA", ""), row)
            rows = list(latest.values())

        observations = []
        for row in rows:
            raw_value = row.get("OBS_VALUE", "")
            try:
                value = float(raw_value)
            except ValueError:
                value = None
            multiplier_text = row.get("UNIT_MULTIPLIER") or "0"
            try:
                scale_factor = 10 ** int(multiplier_text)
            except ValueError:
                scale_factor = 1
            status = row.get("OBS_STATUS", "")
            estimate_type = "projected" if status in {"PRED", "E"} else "unknown"
            row_dimensions = {
                name.lower(): code
                for name, code in row.items()
                if name in dimensions and name not in {"REF_AREA", "INDICATOR"}
                if code and code != "_T"
            }
            country = row.get("REF_AREA", "")
            year = row.get("TIME_PERIOD", "")
            source_link = row.get("SOURCE_LINK") or metadata.source_url
            observations.append(
                Observation(
                    source_id=self.source_id,
                    dataset=f"{self.dataset}: {flow}",
                    series_code=series_code,
                    series_name=metadata.name,
                    geo_code_source=country,
                    geo_iso3=country if len(country) == 3 else None,
                    geo_name=country,
                    time_period=year,
                    value=value,
                    value_display=raw_value or None,
                    unit=row.get("UNIT_MEASURE") or None,
                    scale_factor=scale_factor,
                    dimensions=row_dimensions,
                    estimate_type=estimate_type,
                    status_flags=[status] if status else [],
                    canonical_url=source_link,
                    citation=f"UNICEF Data Warehouse, {indicator}, {country}, {year}.",
                    original=row,
                )
            )
        warnings = [
            "UNICEF unit and dimension codes are retained as published; inspect metadata before comparison."
        ]
        if not observations:
            warnings.append("The official UNICEF API returned no observations for this query.")
        return ObservationResult(
            metadata=metadata,
            observations=observations,
            warnings=warnings,
            query={
                "country_codes": [code.upper() for code in country_codes],
                "start_year": start_year,
                "end_year": end_year,
                "latest_only": latest_only,
                "dimension_selection": "total (_T) for residence, sex and age",
            },
        )
