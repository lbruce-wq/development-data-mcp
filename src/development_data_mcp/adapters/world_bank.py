from __future__ import annotations

from collections.abc import Sequence
from typing import ClassVar

import httpx

from ..models import IndicatorMetadata, Observation, ObservationResult


class WorldBankIndicatorsAdapter:
    source_id = "world_bank"
    dataset = "World Development Indicators"
    base_url = "https://api.worldbank.org/v2"
    _catalogue: ClassVar[list[IndicatorMetadata] | None] = None

    def __init__(self, client: httpx.AsyncClient | None = None) -> None:
        self._client = client

    async def search_indicators(self, query: str, limit: int = 20) -> list[IndicatorMetadata]:
        if self._catalogue is None:
            owns_client = self._client is None
            client = self._client or httpx.AsyncClient(timeout=90)
            try:
                response = await client.get(
                    f"{self.base_url}/indicator",
                    params={"format": "json", "per_page": 30000},
                )
                response.raise_for_status()
                payload = response.json()
                rows = payload[1] if isinstance(payload, list) and len(payload) > 1 else []
                self.__class__._catalogue = [
                    IndicatorMetadata(
                        series_ref=f"{self.source_id}:{row['id']}",
                        source_id=self.source_id,
                        series_code=row["id"],
                        name=row.get("name") or row["id"],
                        description=row.get("sourceNote") or None,
                        unit=row.get("unit") or None,
                        available_dimensions=["country", "year"],
                        source_url=f"https://data.worldbank.org/indicator/{row['id']}",
                        source_note=row.get("sourceNote") or None,
                        source_organization=row.get("sourceOrganization") or None,
                    )
                    for row in rows
                    if row.get("id")
                ]
            finally:
                if owns_client:
                    await client.aclose()
        return list(self._catalogue or [])

    async def get_metadata(self, series_code: str) -> IndicatorMetadata:
        owns_client = self._client is None
        client = self._client or httpx.AsyncClient(timeout=30)
        try:
            response = await client.get(
                f"{self.base_url}/indicator/{series_code}", params={"format": "json"}
            )
            response.raise_for_status()
            payload = response.json()
            if not isinstance(payload, list) or len(payload) < 2 or not payload[1]:
                raise ValueError(f"World Bank indicator not found: {series_code}")
            item = payload[1][0]
            return IndicatorMetadata(
                series_ref=f"{self.source_id}:{series_code}",
                source_id=self.source_id,
                series_code=series_code,
                name=item.get("name") or series_code,
                description=item.get("sourceNote") or None,
                unit=item.get("unit") or None,
                topics=[],
                available_dimensions=["country", "year"],
                source_url=f"https://data.worldbank.org/indicator/{series_code}",
                source_note=item.get("sourceNote") or None,
                source_organization=item.get("sourceOrganization") or None,
            )
        finally:
            if owns_client:
                await client.aclose()

    async def _country_history(self, client, code, series_code, start, end, latest_only):
        """Retry a failed bulk query only when a complete annual series is available."""
        response = await client.get(
            f"{self.base_url}/country/{code}/indicator/{series_code}",
            params={"format": "json", "per_page": 100},
            timeout=10,
        )
        response.raise_for_status()
        payload = response.json()
        if not isinstance(payload, list) or len(payload) != 2 or not isinstance(payload[1], list):
            raise ValueError(f"Invalid World Bank history for {code}.")
        page, rows = payload
        if int(page.get("pages", 0)) != 1 or int(page.get("total", -1)) != len(rows):
            raise ValueError(f"Incomplete World Bank history for {code}. Narrow the query.")
        if any(
            row.get("countryiso3code") != code
            or not str(row.get("date")).isdigit()
            or len(str(row["date"])) != 4
            for row in rows
        ):
            raise ValueError(f"Expected annual World Bank data for {code}.")
        if start is not None:
            rows = [row for row in rows if start <= int(row["date"]) <= end]
        if latest_only and rows:
            year = max(int(row["date"]) for row in rows)
            rows = [row for row in rows if int(row["date"]) == year]
        return rows

    async def get_observations(
        self,
        series_code: str,
        country_codes: Sequence[str],
        start_year: int | None = None,
        end_year: int | None = None,
        latest_only: bool = False,
    ) -> ObservationResult:
        metadata = await self.get_metadata(series_code)
        countries = ";".join(code.upper() for code in country_codes)
        params: dict[str, str | int] = {"format": "json", "per_page": 20000}
        if (start_year is None) != (end_year is None):
            raise ValueError("Supply both start_year and end_year for World Bank ranges.")
        if start_year is not None:
            params["date"] = f"{start_year}:{end_year}"
        if latest_only:
            params["mrv"] = 1

        owns_client = self._client is None
        client = self._client or httpx.AsyncClient(timeout=60)
        try:
            response = await client.get(
                f"{self.base_url}/country/{countries}/indicator/{series_code}", params=params
            )
            fallback = response.status_code in {502, 503, 504} and len(country_codes) <= 5
            if fallback:
                rows = []
                for code in country_codes:
                    rows.extend(
                        await self._country_history(
                            client, code.upper(), series_code, start_year, end_year, latest_only
                        )
                    )
            else:
                response.raise_for_status()
                payload = response.json()
                rows = payload[1] if isinstance(payload, list) and len(payload) > 1 else []
        finally:
            if owns_client:
                await client.aclose()

        observations = []
        for row in rows or []:
            country = row.get("country") or {}
            country_id = row.get("countryiso3code") or ""
            observations.append(
                Observation(
                    source_id=self.source_id,
                    dataset=self.dataset,
                    series_code=series_code,
                    series_name=metadata.name,
                    geo_code_source=country_id,
                    geo_iso3=country_id if len(country_id) == 3 else None,
                    geo_name=country.get("value") or country_id,
                    time_period=str(row.get("date") or ""),
                    value=row.get("value"),
                    unit=metadata.unit,
                    status_flags=[row["obs_status"]] if row.get("obs_status") else [],
                    canonical_url=metadata.source_url,
                    citation=(
                        f"World Bank, {metadata.name} ({series_code}), "
                        f"{country.get('value') or country_id}, {row.get('date')}."
                    ),
                    original=row,
                )
            )

        warnings = []
        if fallback:
            warnings.append(
                "The World Bank bulk request failed. Used individual country histories."
            )
        if not observations:
            warnings.append("The official API returned no observations for this query.")
        if observations and all(item.value is None for item in observations):
            warnings.append("The requested series exists, but all returned observations are null.")
        return ObservationResult(
            metadata=metadata,
            observations=observations,
            warnings=warnings,
            query={
                "country_codes": list(country_codes),
                "start_year": start_year,
                "end_year": end_year,
                "latest_only": latest_only,
            },
        )
