from __future__ import annotations

import asyncio
import json
import sys
from dataclasses import asdict, dataclass

from development_data_mcp.adapters.adb import AdbSdmxAdapter
from development_data_mcp.adapters.faostat import FaostatAdapter
from development_data_mcp.adapters.faostat_auth import FaostatTokenProvider
from development_data_mcp.adapters.ilostat import IlostatAdapter
from development_data_mcp.adapters.imf import ImfDataMapperAdapter
from development_data_mcp.adapters.oecd import OecdSdmxAdapter
from development_data_mcp.adapters.unesco_uis import UnescoUisAdapter
from development_data_mcp.adapters.unicef import UnicefSdmxAdapter
from development_data_mcp.adapters.unsd_sdg import UnsdSdgAdapter
from development_data_mcp.adapters.who_gho import WhoGhoAdapter
from development_data_mcp.adapters.world_bank import WorldBankIndicatorsAdapter
from development_data_mcp.server import search_indicators


@dataclass
class Check:
    id: str
    passed: bool
    detail: str


async def run() -> list[Check]:
    checks: list[Check] = []
    discovery_cases = [
        ("search-world-bank-gdp", "GDP growth annual percent", ["world_bank"], "NY.GDP.MKTP.KD.ZG"),
        ("search-imf-inflation", "inflation", ["imf"], "PCPIPCH"),
        ("search-ilo-unemployment", "unemployment", ["ilostat"], "UNE_"),
        ("search-adb-poverty", "poverty", ["adb"], "DF_KIDB"),
    ]
    for check_id, query, sources, expected in discovery_cases:
        response = await search_indicators(query, sources, 10)
        refs = [item.series_ref for item in response.results]
        checks.append(
            Check(check_id, any(expected in ref for ref in refs), f"{len(refs)} ranked match(es)")
        )
    world_bank = await WorldBankIndicatorsAdapter().get_observations(
        "SP.POP.TOTL", ["UGA"], latest_only=True
    )
    checks.append(
        Check(
            "world-bank-population",
            bool(world_bank.observations and world_bank.observations[0].canonical_url),
            f"{len(world_bank.observations)} cited observation(s)",
        )
    )

    unicef_adapter = UnicefSdmxAdapter()
    unicef = await unicef_adapter.get_observations(
        "DM/DM_POP_TOT", ["UGA"], start_year=2020, latest_only=True
    )
    checks.append(
        Check(
            "unicef-population",
            bool(unicef.observations and unicef.observations[0].scale_factor),
            f"{len(unicef.observations)} observation(s), multiplier preserved",
        )
    )

    who = await WhoGhoAdapter().get_observations(
        "WHOSIS_000001", ["UGA"], start_year=2020, latest_only=True
    )
    has_bounds = bool(who.observations) and all(
        row.lower_bound is not None and row.upper_bound is not None for row in who.observations
    )
    checks.append(
        Check(
            "who-life-expectancy",
            has_bounds,
            f"{len(who.observations)} disaggregated observation(s) with uncertainty",
        )
    )

    searches = await unicef_adapter.search_indicators("stunting", limit=10)
    checks.append(
        Check(
            "unicef-indicator-discovery",
            any("NUTRITION/NT_ANT_HAZ_NE2" in row.series_ref for row in searches),
            f"{len(searches)} matching indicator(s)",
        )
    )

    faostat_tokens = FaostatTokenProvider()
    if faostat_tokens.configured:
        faostat = await FaostatAdapter(faostat_tokens).get_observations(
            "QCL/56/5510", ["UGA", "KEN"], start_year=2020, end_year=2023
        )
        checks.append(
            Check("faostat-maize", bool(faostat.observations), f"{len(faostat.observations)} rows")
        )
    else:
        checks.append(
            Check(
                "faostat-maize",
                True,
                "SKIPPED: configure FAOSTAT_USER and FAOSTAT_PASSWORD for this live check",
            )
        )
    imf = await ImfDataMapperAdapter().get_observations("NGDP_RPCH", ["UGA", "KEN"], 2022, 2024)
    checks.append(
        Check("imf-real-gdp-growth", len(imf.observations) == 6, f"{len(imf.observations)} rows")
    )

    ilo = await IlostatAdapter().get_observations("UNE_DEAP_SEX_AGE_RT", ["UGA"], latest_only=True)
    checks.append(
        Check(
            "ilostat-unemployment",
            bool(ilo.observations and ilo.observations[0].dimensions),
            f"{len(ilo.observations)} disaggregated rows",
        )
    )

    sdg = await UnsdSdgAdapter().get_observations("SI_POV_DAY1", ["UGA", "KEN"], 2019, 2022)
    checks.append(
        Check("unsd-sdg-poverty", bool(sdg.observations), f"{len(sdg.observations)} rows")
    )

    uis_adapter = UnescoUisAdapter()
    uis_matches = await uis_adapter.search_indicators("official entrance age primary", 3)
    uis = await uis_adapter.get_observations(uis_matches[0].series_code, ["UGA"], 2020, 2023)
    checks.append(
        Check("unesco-uis-education", bool(uis.observations), f"{len(uis.observations)} rows")
    )

    adb = await AdbSdmxAdapter().get_observations("DF_NA/A.NGDP_XDC.PHI", ["PHI"], 2020, 2023)
    checks.append(
        Check("adb-national-accounts", len(adb.observations) == 4, f"{len(adb.observations)} rows")
    )

    oecd = await OecdSdmxAdapter().get_observations(
        "OECD.SDD.STES,DSD_STES@DF_FINMARK,/.", ["NZL"], 2022, 2026, True
    )
    checks.append(
        Check("oecd-financial-markets", bool(oecd.observations), f"{len(oecd.observations)} rows")
    )
    return checks


def main() -> None:
    checks = asyncio.run(run())
    print(json.dumps([asdict(check) for check in checks], indent=2))
    if not all(check.passed for check in checks):
        sys.exit(1)


if __name__ == "__main__":
    main()
