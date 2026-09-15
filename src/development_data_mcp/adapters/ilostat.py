from __future__ import annotations

import csv
import io
from collections.abc import Sequence
from typing import ClassVar

import httpx

from ..models import IndicatorMetadata, Observation, ObservationResult


class IlostatAdapter:
    source_id = "ilostat"
    base_url = "https://rplumber.ilo.org/data/indicator/"
    metadata_url = "https://rplumber.ilo.org/metadata/toc/indicator/"
    _catalogue: ClassVar[list[IndicatorMetadata] | None] = None

    def __init__(self, client: httpx.AsyncClient | None = None) -> None:
        self._client = client

    async def search_indicators(self, query: str, limit: int = 20) -> list[IndicatorMetadata]:
        if self._catalogue is None:
            owns = self._client is None
            client = self._client or httpx.AsyncClient(
                timeout=120,
                headers={
                    "User-Agent": "development-indicators-mcp/0.4 (+https://impactengines.ai)"
                },
            )
            try:
                response = await client.get(self.metadata_url, params={"lang": "en"})
                response.raise_for_status()
                rows = list(csv.DictReader(io.StringIO(response.text.lstrip("\ufeff"))))
                self.__class__._catalogue = [
                    IndicatorMetadata(
                        series_ref=f"{self.source_id}:{row['id']}",
                        source_id=self.source_id,
                        series_code=row["id"],
                        name=row.get("indicator.label") or row["id"],
                        description=row.get("rep_var.label") or None,
                        unit=None,
                        topics=[row.get("indicator", "")],
                        available_dimensions=["country", "year", "sex", "classif1", "source"],
                        source_url=f"https://rshiny.ilo.org/dataexplorer/?lang=en&id={row['id']}",
                        source_organization="International Labour Organization",
                    )
                    for row in rows
                    if row.get("id")
                ]
            finally:
                if owns:
                    await client.aclose()
        return list(self._catalogue or [])

    async def get_metadata(self, code: str) -> IndicatorMetadata:
        catalogue = await self.search_indicators(code)
        match = next((item for item in catalogue if item.series_code == code), None)
        if match:
            return match
        return IndicatorMetadata(
            series_ref=f"ilostat:{code}",
            source_id=self.source_id,
            series_code=code,
            name=f"ILOSTAT indicator {code}",
            description="Official ILOSTAT indicator; returned dimensions preserve sex, classification and source.",
            available_dimensions=["country", "year", "sex", "classif1", "source"],
            source_url=f"https://rshiny.ilo.org/dataexplorer/?lang=en&id={code}",
            source_organization="International Labour Organization",
        )

    async def get_observations(
        self,
        series_code: str,
        country_codes: Sequence[str],
        start_year: int | None = None,
        end_year: int | None = None,
        latest_only: bool = False,
    ) -> ObservationResult:
        owns = self._client is None
        client = self._client or httpx.AsyncClient(
            timeout=120,
            follow_redirects=True,
            headers={"User-Agent": "development-indicators-mcp/0.4 (+https://impactengines.ai)"},
        )
        rows = []
        try:
            for iso3 in country_codes:
                response = await client.get(
                    self.base_url, params={"id": series_code, "ref_area": iso3.upper()}
                )
                response.raise_for_status()
                rows.extend(csv.DictReader(io.StringIO(response.text)))
        finally:
            if owns:
                await client.aclose()
        selected = []
        for row in rows:
            year = row.get("time", "")[:4]
            if not year.isdigit():
                continue
            if start_year is not None and int(year) < start_year:
                continue
            if end_year is not None and int(year) > end_year:
                continue
            selected.append(row)
        if latest_only and selected:
            latest = max(int(row["time"][:4]) for row in selected)
            selected = [row for row in selected if int(row["time"][:4]) == latest]
        metadata = await self.get_metadata(series_code)
        observations = []
        for row in selected:
            try:
                value = float(row.get("obs_value", ""))
            except ValueError:
                value = None
            iso3 = row.get("ref_area", "")
            observations.append(
                Observation(
                    source_id=self.source_id,
                    dataset="ILOSTAT",
                    series_code=series_code,
                    series_name=metadata.name,
                    geo_code_source=iso3,
                    geo_iso3=iso3 or None,
                    geo_name=iso3,
                    time_period=row.get("time", ""),
                    value=value,
                    value_display=row.get("obs_value") or None,
                    dimensions={k: row[k] for k in ("sex", "classif1", "source") if row.get(k)},
                    status_flags=[row["obs_status"]] if row.get("obs_status") else [],
                    estimate_type="survey_estimate",
                    canonical_url=metadata.source_url,
                    citation=f"ILOSTAT, {series_code}, {iso3}, {row.get('time', '')}.",
                    original=row,
                )
            )
        return ObservationResult(
            metadata=metadata,
            observations=observations,
            warnings=[] if observations else ["ILOSTAT returned no observations for this query."],
            query={
                "country_codes": list(country_codes),
                "start_year": start_year,
                "end_year": end_year,
                "latest_only": latest_only,
            },
        )
