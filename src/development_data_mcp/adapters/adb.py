from __future__ import annotations

import csv
import io
from collections.abc import Sequence
from typing import ClassVar

import httpx

from ..models import IndicatorMetadata, Observation, ObservationResult


class AdbSdmxAdapter:
    source_id = "adb"
    base_url = "https://kidb.adb.org"
    dataflows: ClassVar[tuple[str, ...]] = (
        "DF_PPSI",
        "DF_KIDB",
        "DF_KIDB_ITG",
        "DF_NA",
    )

    def __init__(self, client: httpx.AsyncClient | None = None) -> None:
        self._client = client

    @staticmethod
    def split_code(code: str) -> tuple[str, str]:
        flow, sep, key = code.partition("/")
        if not sep or not flow:
            raise ValueError("ADB series codes use DATAFLOW/SDMX_KEY format.")
        return flow, key

    async def _get(self, path: str, params=None, accept="application/json") -> httpx.Response:
        owns = self._client is None
        client = self._client or httpx.AsyncClient(timeout=120, follow_redirects=True)
        try:
            response = await client.get(
                f"{self.base_url}/{path}",
                params=params,
                headers={"Accept": accept, "User-Agent": "development-indicators-mcp/0.1"},
            )
            response.raise_for_status()
            return response
        finally:
            if owns:
                await client.aclose()

    async def search_indicators(
        self, query: str, dataflow: str = "DF_PPSI", limit: int = 20
    ) -> list[IndicatorMetadata]:
        flows = self.dataflows if dataflow == "all" else (dataflow,)
        terms = [t.casefold() for t in query.split() if t]
        ranked = []
        for flow in flows:
            rows = (await self._get(f"api/dataflow/indicators/{flow}")).json()
            for row in rows:
                text = " ".join(str(v) for v in row.values()).casefold()
                score = sum(t in text for t in terms)
                if score:
                    code = row["code"]
                    ranked.append(
                        (
                            score,
                            IndicatorMetadata(
                                series_ref=f"adb:{flow}/A.{code}.",
                                source_id=self.source_id,
                                series_code=f"{flow}/A.{code}.",
                                name=row.get("name") or code,
                                description=row.get("description"),
                                unit=row.get("unit"),
                                available_dimensions=["frequency", "indicator", "economy", "year"],
                                source_url="https://kidb.adb.org/",
                                source_organization="Asian Development Bank",
                            ),
                        )
                    )
        ranked.sort(key=lambda x: (-x[0], x[1].name))
        return [x for _, x in ranked[: max(1, min(limit, 50))]]

    async def get_metadata(self, code: str) -> IndicatorMetadata:
        flow, key = self.split_code(code)
        indicator = key.split(".")[1] if "." in key else key
        rows = (await self._get(f"api/dataflow/indicators/{flow}")).json()
        row = next((r for r in rows if r.get("code") == indicator), {})
        return IndicatorMetadata(
            series_ref=f"adb:{code}",
            source_id=self.source_id,
            series_code=code,
            name=row.get("name") or indicator,
            description=row.get("description"),
            unit=row.get("unit"),
            available_dimensions=["frequency", "indicator", "economy", "year"],
            source_url="https://kidb.adb.org/",
            source_organization="Asian Development Bank",
        )

    async def get_observations(
        self,
        series_code: str,
        country_codes: Sequence[str],
        start_year: int | None = None,
        end_year: int | None = None,
        latest_only: bool = False,
    ) -> ObservationResult:
        flow, key = self.split_code(series_code)
        params = {"format": "sdmx-csv"}
        if start_year is not None:
            params["startPeriod"] = start_year
        if end_year is not None:
            params["endPeriod"] = end_year
        response = await self._get(f"api/v5/sdmx/data/ADB,{flow}/{key}", params, "text/csv")
        rows = list(csv.DictReader(io.StringIO(response.text)))
        wanted = {c.upper() for c in country_codes}
        rows = [r for r in rows if r.get("ECONOMY_CODE") in wanted]
        if latest_only and rows:
            latest = max(r.get("TIME_PERIOD", "") for r in rows)
            rows = [r for r in rows if r.get("TIME_PERIOD") == latest]
        metadata = await self.get_metadata(series_code)
        obs = []
        for r in rows:
            try:
                value = float(r.get("OBS_VALUE", ""))
            except ValueError:
                value = None
            iso = r.get("ECONOMY_CODE", "")
            obs.append(
                Observation(
                    source_id=self.source_id,
                    dataset=flow,
                    series_code=series_code,
                    series_name=metadata.name,
                    geo_code_source=iso,
                    geo_iso3=iso or None,
                    geo_name=iso,
                    time_period=r.get("TIME_PERIOD", ""),
                    value=value,
                    value_display=r.get("OBS_VALUE") or None,
                    unit=r.get("UNIT") or metadata.unit,
                    scale_factor=10 ** int(r.get("UNIT_MULT") or 0),
                    status_flags=[r["OBS_STATUS"]] if r.get("OBS_STATUS") else [],
                    dimensions={
                        k: r[k] for k in ("FREQ", "DATA_SOURCE", "METHODOLOGY") if r.get(k)
                    },
                    estimate_type="reported",
                    canonical_url=metadata.source_url,
                    citation=f"ADB Key Indicators Database, {metadata.name}, {iso}, {r.get('TIME_PERIOD')}.",
                    original=r,
                )
            )
        return ObservationResult(
            metadata=metadata,
            observations=obs,
            warnings=[] if obs else ["ADB returned no observations for this query."],
            query={
                "country_codes": list(country_codes),
                "start_year": start_year,
                "end_year": end_year,
                "latest_only": latest_only,
            },
        )
