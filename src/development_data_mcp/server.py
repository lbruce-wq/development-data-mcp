from __future__ import annotations

import asyncio
import os

from mcp.server.fastmcp import FastMCP

from .adapters.faostat import FaostatAdapter
from .adapters.faostat_auth import FaostatTokenProvider
from .adapters.unicef import UnicefSdmxAdapter
from .adapters.who_gho import WhoGhoAdapter
from .adapters.world_bank import WorldBankIndicatorsAdapter
from .registry import (
    indicator_by_ref,
    load_registry,
    search_microdata_catalogues,
    search_seed_indicators,
)

mcp = FastMCP(
    "Development Data MCP",
    instructions=(
        "Search and retrieve official international-development statistics. "
        "Inspect indicator metadata before comparing similarly named series. "
        "Always preserve source citations and warnings."
    ),
    host=os.getenv("MCP_HOST", "127.0.0.1"),
    port=int(os.getenv("MCP_PORT", "8000")),
)

MAX_COUNTRIES_PER_QUERY = 25
MIN_YEAR = 1800
MAX_YEAR = 2200


def validate_observation_query(
    country_codes: list[str], start_year: int | None, end_year: int | None
) -> list[str]:
    """Validate and normalize the common query envelope before contacting providers."""
    if not country_codes:
        raise ValueError("At least one ISO3 country code is required.")
    if len(country_codes) > MAX_COUNTRIES_PER_QUERY:
        raise ValueError(f"A query may contain at most {MAX_COUNTRIES_PER_QUERY} countries.")
    normalized = [code.strip().upper() for code in country_codes]
    invalid = [code for code in normalized if len(code) != 3 or not code.isalpha()]
    if invalid:
        raise ValueError("Country codes must be three-letter ISO3 codes: " + ", ".join(invalid))
    if len(set(normalized)) != len(normalized):
        raise ValueError("Duplicate country codes are not allowed.")
    for label, year in (("start_year", start_year), ("end_year", end_year)):
        if year is not None and not MIN_YEAR <= year <= MAX_YEAR:
            raise ValueError(f"{label} must be between {MIN_YEAR} and {MAX_YEAR}.")
    if start_year is not None and end_year is not None and start_year > end_year:
        raise ValueError("start_year cannot be later than end_year.")
    return normalized


@mcp.tool()
def list_sources(topic: str | None = None) -> list[dict]:
    """List supported and planned official data sources and their access characteristics."""
    sources, _ = load_registry()
    selected = sources
    if topic:
        selected = [source for source in sources if topic.casefold() in source.topics]
    return [source.model_dump() for source in selected]


@mcp.tool()
def get_source_setup(source_id: str) -> dict:
    """Explain source access requirements without exposing server secrets."""
    source = next((item for item in load_registry()[0] if item.id == source_id), None)
    if source is None:
        raise ValueError(f"Unknown source: {source_id}")
    result = source.model_dump()
    if source_id == "faostat":
        result.update(
            {
                "server_configured": FaostatTokenProvider().configured,
                "registration_url": "https://www.fao.org/faostat/",
                "operator_environment_variables": ["FAOSTAT_USER", "FAOSTAT_PASSWORD"],
                "credential_policy": (
                    "Hosted deployments use one server-side service account and request a token "
                    "only when a FAOSTAT query arrives. Credentials and tokens are never returned "
                    "to MCP clients."
                ),
            }
        )
    return result


@mcp.tool()
def find_microdata(query: str, country: str | None = None) -> list[dict]:
    """Find relevant public microdata catalogues and state their access conditions."""
    return search_microdata_catalogues(query=query, country=country)


@mcp.tool()
async def search_indicators(
    query: str, source_ids: list[str] | None = None, limit: int = 10
) -> list[dict]:
    """Search the local indicator metadata index before retrieving observations."""
    results = [
        item.model_dump()
        for item in search_seed_indicators(query=query, source_ids=source_ids, limit=limit)
    ]
    if not source_ids or "who_gho" in source_ids:
        who_results = await WhoGhoAdapter().search_indicators(query=query, limit=limit)
        results.extend(item.model_dump() for item in who_results)
    if not source_ids or "unicef" in source_ids:
        unicef_results = await UnicefSdmxAdapter().search_indicators(query=query, limit=limit)
        results.extend(item.model_dump() for item in unicef_results)
    return results[: max(1, min(limit, 50))]


@mcp.tool()
async def get_indicator_metadata(series_ref: str) -> dict:
    """Retrieve authoritative metadata for a source-qualified series reference."""
    source_id, _, series_code = series_ref.partition(":")
    if source_id == "world_bank" and series_code:
        metadata = await WorldBankIndicatorsAdapter().get_metadata(series_code)
        return metadata.model_dump()
    if source_id == "who_gho" and series_code:
        metadata = await WhoGhoAdapter().get_metadata(series_code)
        return metadata.model_dump()
    if source_id == "unicef" and series_code:
        metadata = await UnicefSdmxAdapter().get_metadata(series_code)
        registered = next(
            (item for item in load_registry()[1] if item.series_ref == series_ref), None
        )
        return (registered or metadata).model_dump()
    if source_id == "faostat" and series_code:
        metadata = await FaostatAdapter().get_metadata(series_code)
        registered = next(
            (item for item in load_registry()[1] if item.series_ref == series_ref), None
        )
        return (registered or metadata).model_dump()
    return indicator_by_ref(series_ref).model_dump()


@mcp.tool()
async def get_observations(
    series_ref: str,
    country_codes: list[str],
    start_year: int | None = None,
    end_year: int | None = None,
    latest_only: bool = False,
) -> dict:
    """Retrieve official observations while retaining metadata, citations and warnings."""
    source_id, _, series_code = series_ref.partition(":")
    if not series_code:
        raise ValueError("series_ref must contain a source and series code separated by ':'.")
    adapters = {
        "world_bank": WorldBankIndicatorsAdapter,
        "who_gho": WhoGhoAdapter,
        "unicef": UnicefSdmxAdapter,
        "faostat": FaostatAdapter,
    }
    if source_id not in adapters:
        raise ValueError(
            f"Observation retrieval is not active for source '{source_id}'."
        )
    country_codes = validate_observation_query(country_codes, start_year, end_year)
    result = await adapters[source_id]().get_observations(
        series_code=series_code,
        country_codes=country_codes,
        start_year=start_year,
        end_year=end_year,
        latest_only=latest_only,
    )
    return result.model_dump()


@mcp.tool()
async def compare_observations(
    series_refs: list[str],
    country_codes: list[str],
    start_year: int | None = None,
    end_year: int | None = None,
    latest_only: bool = False,
) -> dict:
    """Retrieve series side by side and flag obvious metadata differences without merging them."""
    if len(series_refs) < 2 or len(series_refs) > 5:
        raise ValueError("Provide between two and five series_refs.")
    results = await asyncio.gather(
        *(
            get_observations(
                series_ref=series_ref,
                country_codes=country_codes,
                start_year=start_year,
                end_year=end_year,
                latest_only=latest_only,
            )
            for series_ref in series_refs
        )
    )
    units = {result["metadata"].get("unit") for result in results}
    definitions = {result["metadata"].get("description") for result in results}
    observation_units = {
        row.get("unit") for result in results for row in result["observations"] if row.get("unit")
    }
    scale_factors = {
        row.get("scale_factor") for result in results for row in result["observations"]
    }
    warnings = [
        "Series are returned separately. Similar names do not establish statistical comparability."
    ]
    if len(units) > 1 or len(observation_units) > 1:
        warnings.append("Units differ across the requested series.")
    if len(scale_factors) > 1:
        warnings.append(
            "Provider multipliers differ; compare normalized_value rather than the raw value field."
        )
    if len(definitions) > 1:
        warnings.append("Definitions or methodological descriptions differ across the series.")
    return {"series": results, "comparability_warnings": warnings}


def main() -> None:
    transport = os.getenv("MCP_TRANSPORT", "stdio")
    if transport not in {"stdio", "streamable-http"}:
        raise ValueError("MCP_TRANSPORT must be 'stdio' or 'streamable-http'.")
    mcp.run(transport=transport)


if __name__ == "__main__":
    main()
