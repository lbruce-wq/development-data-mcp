from __future__ import annotations

from collections.abc import Sequence
from typing import ClassVar

import httpx

from ..models import IndicatorMetadata, Observation, ObservationResult


class ImfDataMapperAdapter:
    source_id = "imf"
    base_url = "https://www.imf.org/external/datamapper/api/v1"
    _indicators: ClassVar[dict | None] = None

    def __init__(self, client: httpx.AsyncClient | None = None) -> None:
        self._client = client

    async def _json(self, path: str) -> dict:
        owns = self._client is None
        client = self._client or httpx.AsyncClient(timeout=90, follow_redirects=True)
        try:
            response = await client.get(f"{self.base_url}/{path}")
            response.raise_for_status()
            return response.json()
        finally:
            if owns:
                await client.aclose()

    async def search_indicators(self, query: str, limit: int = 20) -> list[IndicatorMetadata]:
        payload = await self._indicator_catalogue()
        return [self._metadata(code, item) for code, item in payload.items()]

    def _metadata(self, code: str, item: dict) -> IndicatorMetadata:
        return IndicatorMetadata(
            series_ref=f"imf:{code}",
            source_id=self.source_id,
            series_code=code,
            name=item.get("label") or code,
            description=item.get("description"),
            unit=item.get("unit"),
            available_dimensions=["country", "year"],
            source_url=f"https://www.imf.org/external/datamapper/{code}",
            source_organization="International Monetary Fund",
        )

    async def get_metadata(self, code: str) -> IndicatorMetadata:
        item = (await self._indicator_catalogue()).get(code)
        if not item:
            raise ValueError(f"Unknown IMF DataMapper indicator: {code}")
        return self._metadata(code, item)

    async def _indicator_catalogue(self) -> dict:
        if self._indicators is None:
            type(self)._indicators = (await self._json("indicators")).get("indicators", {})
        return self._indicators or {}

    async def get_observations(
        self,
        series_code: str,
        country_codes: Sequence[str],
        start_year: int | None = None,
        end_year: int | None = None,
        latest_only: bool = False,
    ) -> ObservationResult:
        metadata = await self.get_metadata(series_code)
        values = (await self._json(series_code)).get("values", {}).get(series_code, {})
        observations = []
        for iso3 in country_codes:
            rows = values.get(iso3.upper(), {})
            years = sorted(rows, reverse=latest_only)
            if latest_only and years:
                years = years[:1]
            for year in years:
                if start_year is not None and int(year) < start_year:
                    continue
                if end_year is not None and int(year) > end_year:
                    continue
                value = rows[year]
                observations.append(
                    Observation(
                        source_id=self.source_id,
                        dataset="DataMapper",
                        series_code=series_code,
                        series_name=metadata.name,
                        geo_code_source=iso3.upper(),
                        geo_iso3=iso3.upper(),
                        geo_name=iso3.upper(),
                        time_period=str(year),
                        value=value,
                        value_display=str(value),
                        unit=metadata.unit,
                        estimate_type="projected" if int(year) > 2025 else "unknown",
                        canonical_url=metadata.source_url,
                        citation=f"IMF DataMapper, {metadata.name}, {iso3.upper()}, {year}.",
                    )
                )
        return ObservationResult(
            metadata=metadata,
            observations=observations,
            warnings=[] if observations else ["IMF returned no observations for this query."],
            query={
                "country_codes": list(country_codes),
                "start_year": start_year,
                "end_year": end_year,
                "latest_only": latest_only,
            },
        )
