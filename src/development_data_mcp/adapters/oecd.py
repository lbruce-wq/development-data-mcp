from __future__ import annotations

import csv
import io
from collections.abc import Sequence

import httpx

from ..models import IndicatorMetadata, Observation, ObservationResult


class OecdSdmxAdapter:
    source_id = "oecd"
    base_url = "https://sdmx.oecd.org/public/rest/v1"

    def __init__(self, client: httpx.AsyncClient | None = None) -> None:
        self._client = client

    @staticmethod
    def split_code(code: str) -> tuple[str, str]:
        flow, sep, key = code.partition("/")
        if not sep or "," not in flow:
            raise ValueError("OECD series codes use AGENCY,FLOW,VERSION/KEY format.")
        return flow, key or "."

    async def get_metadata(self, code: str) -> IndicatorMetadata:
        flow, key = self.split_code(code)
        return IndicatorMetadata(
            series_ref=f"oecd:{code}",
            source_id=self.source_id,
            series_code=code,
            name=f"OECD SDMX series {flow} / {key}",
            description="Official OECD SDMX dataflow and key; observation dimensions are preserved from SDMX-CSV.",
            available_dimensions=["REF_AREA", "TIME_PERIOD", "FREQ", "MEASURE", "UNIT_MEASURE"],
            source_url=f"https://sdmx.oecd.org/public/rest/v1/data/{flow}/{key}",
            source_organization="Organisation for Economic Co-operation and Development",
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
        params = {"startPeriod": start_year, "endPeriod": end_year}
        if latest_only:
            params["lastNObservations"] = 1
        owns = self._client is None
        client = self._client or httpx.AsyncClient(timeout=180, follow_redirects=True)
        try:
            response = await client.get(
                f"{self.base_url}/data/{flow}/{key}",
                params={k: v for k, v in params.items() if v is not None},
                headers={"Accept": "application/vnd.sdmx.data+csv;version=2.0"},
            )
            response.raise_for_status()
            rows = list(csv.DictReader(io.StringIO(response.text)))
        finally:
            if owns:
                await client.aclose()
        wanted = {c.upper() for c in country_codes}
        rows = [r for r in rows if r.get("REF_AREA") in wanted]
        metadata = await self.get_metadata(series_code)
        observations = []
        for row in rows:
            try:
                value = float(row.get("OBS_VALUE", ""))
            except ValueError:
                value = None
            multiplier = 10 ** int(row.get("UNIT_MULT") or 0)
            known = {
                "REF_AREA",
                "TIME_PERIOD",
                "OBS_VALUE",
                "OBS_STATUS",
                "UNIT_MEASURE",
                "UNIT_MULT",
            }
            observations.append(
                Observation(
                    source_id=self.source_id,
                    dataset=flow,
                    series_code=series_code,
                    series_name=metadata.name,
                    geo_code_source=row.get("REF_AREA", ""),
                    geo_iso3=row.get("REF_AREA") or None,
                    geo_name=row.get("REF_AREA", ""),
                    time_period=row.get("TIME_PERIOD", ""),
                    value=value,
                    value_display=row.get("OBS_VALUE") or None,
                    unit=row.get("UNIT_MEASURE") or None,
                    scale_factor=multiplier,
                    dimensions={k: v for k, v in row.items() if k not in known and v},
                    status_flags=[row["OBS_STATUS"]] if row.get("OBS_STATUS") else [],
                    estimate_type="unknown",
                    canonical_url=metadata.source_url,
                    citation=f"OECD Data Explorer, {flow}, {row.get('REF_AREA')}, {row.get('TIME_PERIOD')}.",
                    original=row,
                )
            )
        return ObservationResult(
            metadata=metadata,
            observations=observations,
            warnings=[]
            if observations
            else ["OECD returned no observations for the requested key/countries."],
            query={
                "country_codes": list(country_codes),
                "start_year": start_year,
                "end_year": end_year,
                "latest_only": latest_only,
            },
        )
