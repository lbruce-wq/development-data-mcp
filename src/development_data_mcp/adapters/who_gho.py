from __future__ import annotations

from collections.abc import Sequence

import httpx

from ..models import IndicatorMetadata, Observation, ObservationResult


class WhoGhoAdapter:
    source_id = "who_gho"
    dataset = "WHO Global Health Observatory"
    base_url = "https://ghoapi.azureedge.net/api"

    def __init__(self, client: httpx.AsyncClient | None = None) -> None:
        self._client = client

    async def _get_json(self, path: str, params: dict | None = None) -> dict:
        owns_client = self._client is None
        client = self._client or httpx.AsyncClient(timeout=60)
        try:
            response = await client.get(f"{self.base_url}/{path}", params=params)
            response.raise_for_status()
            return response.json()
        finally:
            if owns_client:
                await client.aclose()

    async def get_metadata(self, series_code: str) -> IndicatorMetadata:
        payload = await self._get_json(
            "Indicator", {"$filter": f"IndicatorCode eq '{series_code}'", "$top": 1}
        )
        rows = payload.get("value", [])
        if not rows:
            raise ValueError(f"WHO GHO indicator not found: {series_code}")
        item = rows[0]
        return IndicatorMetadata(
            series_ref=f"{self.source_id}:{series_code}",
            source_id=self.source_id,
            series_code=series_code,
            name=item.get("IndicatorName") or series_code,
            description=item.get("IndicatorName") or None,
            available_dimensions=["country", "year", "Dim1", "Dim2", "Dim3"],
            source_url=f"https://www.who.int/data/gho/data/indicators/indicator-details/GHO/{series_code}",
            source_organization="World Health Organization",
        )

    async def search_indicators(self, query: str, limit: int = 10) -> list[IndicatorMetadata]:
        safe_query = query.replace("'", "''")
        payload = await self._get_json(
            "Indicator",
            {
                "$filter": f"contains(tolower(IndicatorName), tolower('{safe_query}'))",
                "$top": max(1, min(limit, 50)),
            },
        )
        return [
            IndicatorMetadata(
                series_ref=f"{self.source_id}:{row['IndicatorCode']}",
                source_id=self.source_id,
                series_code=row["IndicatorCode"],
                name=row.get("IndicatorName") or row["IndicatorCode"],
                description=row.get("IndicatorName"),
                available_dimensions=["country", "year", "Dim1", "Dim2", "Dim3"],
                source_url=(
                    "https://www.who.int/data/gho/data/indicators/indicator-details/GHO/"
                    f"{row['IndicatorCode']}"
                ),
                source_organization="World Health Organization",
            )
            for row in payload.get("value", [])
        ]

    async def get_observations(
        self,
        series_code: str,
        country_codes: Sequence[str],
        start_year: int | None = None,
        end_year: int | None = None,
        latest_only: bool = False,
    ) -> ObservationResult:
        metadata = await self.get_metadata(series_code)
        countries = [code.upper() for code in country_codes]
        country_filter = " or ".join(f"SpatialDim eq '{code}'" for code in countries)
        filters = [f"({country_filter})"]
        if start_year is not None:
            filters.append(f"TimeDim ge {start_year}")
        if end_year is not None:
            filters.append(f"TimeDim le {end_year}")
        payload = await self._get_json(
            series_code,
            {"$filter": " and ".join(filters), "$orderby": "SpatialDim,TimeDim desc"},
        )
        rows = payload.get("value", [])
        if latest_only:
            latest: dict[tuple, dict] = {}
            for row in rows:
                dimension_key = (
                    row.get("SpatialDim"),
                    row.get("Dim1Type"),
                    row.get("Dim1"),
                    row.get("Dim2Type"),
                    row.get("Dim2"),
                    row.get("Dim3Type"),
                    row.get("Dim3"),
                )
                latest.setdefault(dimension_key, row)
            rows = list(latest.values())

        observations = []
        for row in rows:
            dimensions = {
                str(row[type_key]): str(row[value_key])
                for type_key, value_key in (
                    ("Dim1Type", "Dim1"),
                    ("Dim2Type", "Dim2"),
                    ("Dim3Type", "Dim3"),
                )
                if row.get(type_key) and row.get(value_key)
            }
            code = row.get("SpatialDim") or ""
            year = str(row.get("TimeDim") or row.get("TimeDimensionValue") or "")
            observations.append(
                Observation(
                    source_id=self.source_id,
                    dataset=self.dataset,
                    series_code=series_code,
                    series_name=metadata.name,
                    geo_code_source=code,
                    geo_iso3=code if len(code) == 3 else None,
                    geo_name=code,
                    time_period=year,
                    value=row.get("NumericValue"),
                    value_display=row.get("Value"),
                    lower_bound=row.get("Low"),
                    upper_bound=row.get("High"),
                    dimensions=dimensions,
                    estimate_type="unknown",
                    source_updated_at=row.get("Date"),
                    canonical_url=metadata.source_url,
                    citation=f"WHO Global Health Observatory, {metadata.name} ({series_code}), {code}, {year}.",
                    original=row,
                )
            )
        warnings = []
        if not observations:
            warnings.append("The official WHO API returned no observations for this query.")
        return ObservationResult(
            metadata=metadata,
            observations=observations,
            warnings=warnings,
            query={
                "country_codes": countries,
                "start_year": start_year,
                "end_year": end_year,
                "latest_only": latest_only,
            },
        )
