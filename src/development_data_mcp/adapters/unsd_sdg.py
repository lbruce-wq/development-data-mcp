from __future__ import annotations

from collections.abc import Sequence
from typing import ClassVar

import httpx
import pycountry

from ..models import IndicatorMetadata, Observation, ObservationResult


class UnsdSdgAdapter:
    source_id = "unsd_sdg"
    base_url = "https://unstats.un.org/SDGAPI/v1/sdg"
    _series: ClassVar[list[dict] | None] = None

    def __init__(self, client: httpx.AsyncClient | None = None) -> None:
        self._client = client

    async def _json(self, path: str, params=None) -> dict | list:
        owns = self._client is None
        client = self._client or httpx.AsyncClient(timeout=120, follow_redirects=True)
        try:
            response = await client.get(f"{self.base_url}/{path}", params=params)
            response.raise_for_status()
            return response.json()
        finally:
            if owns:
                await client.aclose()

    async def search_indicators(self, query: str, limit: int = 20) -> list[IndicatorMetadata]:
        terms = [term.casefold() for term in query.split() if term.strip()]
        if self._series is None:
            type(self)._series = await self._json("Series/List")
        rows = self._series or []
        ranked = []
        for row in rows:
            text = " ".join(
                [
                    row.get("code", ""),
                    row.get("description", ""),
                    " ".join(row.get("indicator", [])),
                ]
            ).casefold()
            score = sum(term in text for term in terms)
            if score:
                ranked.append((score, self._metadata(row)))
        ranked.sort(key=lambda item: (-item[0], item[1].name))
        return [item for _, item in ranked[: max(1, min(limit, 50))]]

    def _metadata(self, row: dict) -> IndicatorMetadata:
        code = row["code"]
        return IndicatorMetadata(
            series_ref=f"unsd_sdg:{code}",
            source_id=self.source_id,
            series_code=code,
            name=row.get("description") or code,
            description="UN Global SDG Indicators Database series "
            + ", ".join(row.get("indicator", [])),
            available_dimensions=["country", "year", "sex", "age", "location", "reporting_type"],
            source_url="https://unstats.un.org/sdgs/dataportal/database",
            source_organization="United Nations Statistics Division",
        )

    async def get_metadata(self, code: str) -> IndicatorMetadata:
        rows = await self._json(f"Series/{code}/List")
        if isinstance(rows, list) and rows:
            return self._metadata(rows[0])
        raise ValueError(f"Unknown UNSD SDG series: {code}")

    @staticmethod
    def _area_code(iso3: str) -> str:
        country = pycountry.countries.get(alpha_3=iso3.upper())
        if not country:
            raise ValueError(f"UNSD numeric country mapping unavailable for: {iso3}")
        return str(int(country.numeric))

    async def get_observations(
        self,
        series_code: str,
        country_codes: Sequence[str],
        start_year: int | None = None,
        end_year: int | None = None,
        latest_only: bool = False,
    ) -> ObservationResult:
        params: list[tuple[str, str | int]] = [("seriesCode", series_code), ("pageSize", 1000)]
        for code in country_codes:
            params.append(("areaCode", self._area_code(code)))
        if start_year is not None:
            params.append(("timePeriodStart", start_year))
        if end_year is not None:
            params.append(("timePeriodEnd", end_year))
        payload = await self._json("Series/Data", params)
        rows = payload.get("data", [])
        metadata = self._metadata(
            {
                "code": series_code,
                "description": rows[0].get("seriesDescription", series_code)
                if rows
                else series_code,
                "indicator": rows[0].get("indicator", []) if rows else [],
            }
        )
        iso_by_numeric = {self._area_code(code): code.upper() for code in country_codes}
        if latest_only and rows:
            latest = max(float(row.get("timePeriodStart", 0)) for row in rows)
            rows = [row for row in rows if float(row.get("timePeriodStart", 0)) == latest]
        observations = []
        for row in rows:
            raw = row.get("value")
            try:
                value = float(str(raw).replace(",", ""))
            except (TypeError, ValueError):
                value = None
            numeric = str(row.get("geoAreaCode", ""))
            iso3 = iso_by_numeric.get(numeric)
            nature = row.get("attributes", {}).get("Nature", "")
            observations.append(
                Observation(
                    source_id=self.source_id,
                    dataset="UN SDG Global Database",
                    series_code=series_code,
                    series_name=metadata.name,
                    geo_code_source=numeric,
                    geo_iso3=iso3,
                    geo_name=row.get("geoAreaName") or iso3 or numeric,
                    time_period=str(int(float(row.get("timePeriodStart")))),
                    value=value,
                    value_display=str(raw) if raw is not None else None,
                    lower_bound=row.get("lowerBound"),
                    upper_bound=row.get("upperBound"),
                    unit=row.get("attributes", {}).get("Units"),
                    dimensions=row.get("dimensions", {}),
                    estimate_type={"E": "survey_estimate", "M": "modelled"}.get(nature, "reported"),
                    status_flags=[nature] if nature else [],
                    canonical_url=metadata.source_url,
                    citation=f"UNSD Global SDG Indicators Database, {metadata.name}, {row.get('geoAreaName')}, {row.get('timePeriodStart')}.",
                    original=row,
                )
            )
        return ObservationResult(
            metadata=metadata,
            observations=observations,
            warnings=[]
            if observations
            else ["UNSD SDG API returned no observations for this query."],
            query={
                "country_codes": list(country_codes),
                "start_year": start_year,
                "end_year": end_year,
                "latest_only": latest_only,
            },
        )
