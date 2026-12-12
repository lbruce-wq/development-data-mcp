from __future__ import annotations

import os
from collections.abc import Sequence

import httpx

from ..latest import latest_observations
from ..models import IndicatorMetadata, Observation, ObservationResult


class UnPopulationAdapter:
    source_id = "un_population"
    base_url = "https://population.un.org/dataportalapi/api/v1"

    def __init__(self, token: str | None = None, client: httpx.AsyncClient | None = None) -> None:
        self.token = token or os.getenv("UN_POPULATION_TOKEN")
        self._client = client

    async def _json(self, path: str, params=None, protected=False):
        if protected and not self.token:
            raise RuntimeError(
                "UN Population Data Portal observations require UN_POPULATION_TOKEN from the portal's API registration."
            )
        owns = self._client is None
        client = self._client or httpx.AsyncClient(timeout=120, follow_redirects=True)
        try:
            headers = {"Authorization": f"Bearer {self.token}"} if protected else {}
            r = await client.get(f"{self.base_url}/{path}", params=params, headers=headers)
            r.raise_for_status()
            return r.json()
        finally:
            if owns:
                await client.aclose()

    def _metadata(self, row: dict) -> IndicatorMetadata:
        code = str(row["id"])
        return IndicatorMetadata(
            series_ref=f"un_population:{code}",
            source_id=self.source_id,
            series_code=code,
            name=row.get("displayName") or row.get("name") or code,
            description=row.get("description"),
            unit=row.get("unit"),
            available_dimensions=[
                x
                for x, on in (
                    ("age", row.get("dimAge")),
                    ("sex", row.get("dimSex")),
                    ("variant", row.get("dimVariant")),
                    ("category", row.get("dimCategory")),
                )
                if on
            ]
            + ["country", "year"],
            source_url="https://population.un.org/dataportal/",
            source_organization="United Nations Population Division",
        )

    async def search_indicators(self, query: str, limit: int = 20) -> list[IndicatorMetadata]:
        rows = (await self._json("indicators", {"pageSize": 100})).get("data", [])
        terms = [t.casefold() for t in query.split() if t]
        rank = []
        for row in rows:
            text = " ".join(str(v) for v in row.values()).casefold()
            score = sum(t in text for t in terms)
            if score:
                rank.append((score, self._metadata(row)))
        rank.sort(key=lambda x: (-x[0], x[1].name))
        return [x for _, x in rank[: max(1, min(limit, 50))]]

    async def get_metadata(self, code: str) -> IndicatorMetadata:
        rows = await self._json(f"indicators/{code}")
        row = rows[0] if isinstance(rows, list) and rows else None
        if not row:
            raise ValueError(f"Unknown UN Population indicator: {code}")
        return self._metadata(row)

    async def get_observations(
        self,
        series_code: str,
        country_codes: Sequence[str],
        start_year: int | None = None,
        end_year: int | None = None,
        latest_only: bool = False,
    ) -> ObservationResult:
        if not self.token:
            raise RuntimeError("UN Population observations require UN_POPULATION_TOKEN.")
        locations = (await self._json("locations", {"pageSize": 1000})).get("data", [])
        by_iso = {r.get("iso3"): str(r["id"]) for r in locations}
        missing = [c for c in country_codes if c.upper() not in by_iso]
        if missing:
            raise ValueError(
                "UN Population location mapping unavailable for: " + ", ".join(missing)
            )
        params = {"startYear": start_year, "endYear": end_year, "pageSize": 100}
        path = f"data/indicators/{series_code}/locations/{','.join(by_iso[c.upper()] for c in country_codes)}"
        params = {k: v for k, v in params.items() if v is not None}
        rows = []
        previous = None
        for page in range(1, 101):
            payload = await self._json(path, {**params, "pageNumber": page}, True)
            batch = payload["data"]
            if page > 1 and (not batch or batch == previous):
                raise ValueError("Incomplete UN Population pages. Narrow the year range.")
            rows.extend(batch)
            previous = batch
            if not payload.get("nextPage") and page >= int(payload.get("pages") or 1):
                break
        else:
            raise ValueError("UN Population query too large. Narrow the year range.")
        meta = await self.get_metadata(series_code)
        iso_by_id = {str(r["id"]): r.get("iso3") for r in locations}
        obs = []
        for r in rows:
            loc = str(r.get("locationId") or r.get("location"))
            iso = iso_by_id.get(loc)
            year = str(r.get("timeLabel") or r.get("timeMid") or r.get("year"))
            value = r.get("value")
            obs.append(
                Observation(
                    source_id=self.source_id,
                    dataset="UN Data Portal",
                    series_code=series_code,
                    series_name=meta.name,
                    geo_code_source=loc,
                    geo_iso3=iso,
                    geo_name=r.get("locationName") or iso or loc,
                    time_period=year,
                    value=value,
                    value_display=str(value) if value is not None else None,
                    unit=meta.unit,
                    dimensions={
                        k: str(r[k])
                        for k in ("sex", "age", "variant", "category")
                        if r.get(k) is not None
                    },
                    estimate_type="projected" if r.get("variant") else "unknown",
                    canonical_url=meta.source_url,
                    citation=f"UN Population Division, {meta.name}, {iso}, {year}.",
                    original=r,
                )
            )
        if latest_only:
            obs = latest_observations(obs)
        return ObservationResult(
            metadata=meta,
            observations=obs,
            warnings=[] if obs else ["UN Population API returned no observations."],
            query={
                "country_codes": list(country_codes),
                "start_year": start_year,
                "end_year": end_year,
                "latest_only": latest_only,
            },
        )
