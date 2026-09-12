from __future__ import annotations

import asyncio
import json
import sys
from dataclasses import asdict, dataclass

from development_data_mcp.adapters.faostat import FaostatAdapter
from development_data_mcp.adapters.faostat_auth import FaostatTokenProvider
from development_data_mcp.adapters.unicef import UnicefSdmxAdapter
from development_data_mcp.adapters.who_gho import WhoGhoAdapter
from development_data_mcp.adapters.world_bank import WorldBankIndicatorsAdapter


@dataclass
class Check:
    id: str
    passed: bool
    detail: str


async def run() -> list[Check]:
    checks: list[Check] = []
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
    return checks


def main() -> None:
    checks = asyncio.run(run())
    print(json.dumps([asdict(check) for check in checks], indent=2))
    if not all(check.passed for check in checks):
        sys.exit(1)


if __name__ == "__main__":
    main()
