from __future__ import annotations

from collections.abc import Sequence
from typing import ClassVar

import httpx

from ..models import IndicatorMetadata, Observation, ObservationResult


class UnescoUisAdapter:
    source_id = "unesco_uis"
    base_url = "https://api.uis.unesco.org/api/public"
    _definitions: ClassVar[list[dict] | None] = None

    def __init__(self, client: httpx.AsyncClient | None = None) -> None:
        self._client = client

    async def _json(self, path: str, params=None):
        owns = self._client is None
        client = self._client or httpx.AsyncClient(timeout=120, follow_redirects=True)
        try:
            response = await client.get(f"{self.base_url}/{path}", params=params)
            response.raise_for_status()
            return response.json()
        finally:
            if owns:
                await client.aclose()

    async def definitions(self) -> list[dict]:
        if self._definitions is None:
            type(self)._definitions = await self._json("definitions/indicators")
        return self._definitions or []

    def _metadata(self, row: dict) -> IndicatorMetadata:
        code = str(row.get("indicatorCode") or row.get("id"))
        return IndicatorMetadata(
            series_ref=f"unesco_uis:{code}",
            source_id=self.source_id,
            series_code=code,
            name=row.get("name") or code,
            description=row.get("definition") or row.get("description"),
            unit=row.get("unit"),
            topics=[str(row.get("theme", "education")).casefold()],
            available_dimensions=["country", "year"],
            source_url="https://databrowser.uis.unesco.org/",
            source_note=row.get("lastDataUpdateDescription"),
            source_organization="UNESCO Institute for Statistics",
        )

    async def search_indicators(self, query: str, limit: int = 20) -> list[IndicatorMetadata]:
        terms = [term.casefold() for term in query.split() if term.strip()]
        ranked = []
        for row in await self.definitions():
            text = " ".join(str(v) for v in row.values()).casefold()
            score = sum(t in text for t in terms)
            if score:
                ranked.append((score, self._metadata(row)))
        ranked.sort(key=lambda x: (-x[0], x[1].name))
        return [x for _, x in ranked[: max(1, min(limit, 50))]]

    async def get_metadata(self, code: str) -> IndicatorMetadata:
        row = next(
            (r for r in await self.definitions() if str(r.get("indicatorCode")) == code), None
        )
        if not row:
            raise ValueError(f"Unknown UNESCO UIS indicator: {code}")
        return self._metadata(row)

    async def get_observations(
        self,
        series_code: str,
        country_codes: Sequence[str],
        start_year: int | None = None,
        end_year: int | None = None,
        latest_only: bool = False,
    ) -> ObservationResult:
        metadata = await self.get_metadata(series_code)
        rows = []
        for iso3 in country_codes:
            payload = await self._json(
                "data/indicators", {"geoUnit": iso3.upper(), "indicator": series_code}
            )
            rows.extend(payload.get("records", []))
        rows = [
            r
            for r in rows
            if (start_year is None or int(r["year"]) >= start_year)
            and (end_year is None or int(r["year"]) <= end_year)
        ]
        if latest_only and rows:
            latest = max(int(r["year"]) for r in rows)
            rows = [r for r in rows if int(r["year"]) == latest]
        observations = [
            Observation(
                source_id=self.source_id,
                dataset="UIS Data Browser",
                series_code=series_code,
                series_name=metadata.name,
                geo_code_source=r["geoUnit"],
                geo_iso3=r["geoUnit"],
                geo_name=r["geoUnit"],
                time_period=str(r["year"]),
                value=r.get("value"),
                value_display=str(r.get("value")) if r.get("value") is not None else None,
                unit=metadata.unit,
                scale_factor=10 ** int(r.get("magnitude") or 0),
                status_flags=[r["qualifier"]] if r.get("qualifier") else [],
                estimate_type="reported",
                canonical_url=metadata.source_url,
                citation=f"UNESCO UIS, {metadata.name}, {r['geoUnit']}, {r['year']}.",
                original=r,
            )
            for r in rows
        ]
        return ObservationResult(
            metadata=metadata,
            observations=observations,
            warnings=[]
            if observations
            else ["UNESCO UIS returned no observations for this query."],
            query={
                "country_codes": list(country_codes),
                "start_year": start_year,
                "end_year": end_year,
                "latest_only": latest_only,
            },
        )
