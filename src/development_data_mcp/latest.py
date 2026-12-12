"""Select the most recent reporting period independently for each population."""

import re

from .models import Observation


def latest_observations(rows: list[Observation]) -> list[Observation]:
    def group(row):
        return row.geo_iso3 or row.geo_code_source, tuple(sorted(row.dimensions.items()))

    def period(row):
        return tuple(map(int, re.findall(r"\d+", row.time_period)))

    latest = {}
    for row in rows:
        key = group(row)
        latest[key] = max(latest.get(key, ()), period(row))
    return [row for row in rows if period(row) == latest[group(row)]]
