from __future__ import annotations

import os

from mcp.server.fastmcp import FastMCP

from .adapters.world_bank import WorldBankIndicatorsAdapter
from .registry import indicator_by_ref, load_registry, search_seed_indicators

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


@mcp.tool()
def list_sources(topic: str | None = None) -> list[dict]:
    """List supported and planned official data sources and their access characteristics."""
    sources, _ = load_registry()
    selected = sources
    if topic:
        selected = [source for source in sources if topic.casefold() in source.topics]
    return [source.model_dump() for source in selected]


@mcp.tool()
def search_indicators(
    query: str, source_ids: list[str] | None = None, limit: int = 10
) -> list[dict]:
    """Search the local indicator metadata index before retrieving observations."""
    return [
        item.model_dump()
        for item in search_seed_indicators(query=query, source_ids=source_ids, limit=limit)
    ]


@mcp.tool()
async def get_indicator_metadata(series_ref: str) -> dict:
    """Retrieve authoritative metadata for a source-qualified series reference."""
    source_id, _, series_code = series_ref.partition(":")
    if source_id == "world_bank" and series_code:
        metadata = await WorldBankIndicatorsAdapter().get_metadata(series_code)
        return metadata.model_dump()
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
    if source_id != "world_bank" or not series_code:
        raise ValueError(
            "This milestone currently retrieves observations only for world_bank series references."
        )
    if not country_codes:
        raise ValueError("At least one ISO3 country code is required.")
    result = await WorldBankIndicatorsAdapter().get_observations(
        series_code=series_code,
        country_codes=country_codes,
        start_year=start_year,
        end_year=end_year,
        latest_only=latest_only,
    )
    return result.model_dump()


def main() -> None:
    transport = os.getenv("MCP_TRANSPORT", "stdio")
    if transport not in {"stdio", "streamable-http"}:
        raise ValueError("MCP_TRANSPORT must be 'stdio' or 'streamable-http'.")
    mcp.run(transport=transport)


if __name__ == "__main__":
    main()
