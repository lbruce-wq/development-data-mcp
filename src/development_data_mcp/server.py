from __future__ import annotations

import asyncio
import json
import os
from datetime import UTC, datetime
from time import monotonic
from typing import Any

import pycountry
from mcp.server.fastmcp import FastMCP
from mcp.types import CallToolResult, TextContent

from .adapters.adb import AdbSdmxAdapter
from .adapters.faostat import FaostatAdapter
from .adapters.faostat_auth import FaostatTokenProvider
from .adapters.ilostat import IlostatAdapter
from .adapters.imf import ImfDataMapperAdapter
from .adapters.oecd import OecdSdmxAdapter
from .adapters.un_population import UnPopulationAdapter
from .adapters.unesco_uis import UnescoUisAdapter
from .adapters.unicef import UnicefSdmxAdapter
from .adapters.unsd_sdg import UnsdSdgAdapter
from .adapters.who_gho import WhoGhoAdapter
from .adapters.world_bank import WorldBankIndicatorsAdapter
from .models import (
    CataloguePage,
    ComparisonResult,
    GeographyResolutionResponse,
    IndicatorMetadata,
    ObservationResult,
    ResolvedGeography,
    SearchResponse,
    SourceError,
    SourceListResponse,
    SourceSetupResponse,
    UnresolvedGeography,
)
from .registry import (
    indicator_by_ref,
    load_registry,
    search_microdata_catalogues,
    search_seed_indicators,
)
from .relevance import rank_indicators

SERVER_VERSION = "0.4.2"
SEARCH_CACHE_TTL_SECONDS = 900
MAX_SEARCH_ENTRIES = 128
SEARCH_PROVIDER_TIMEOUT_SECONDS = 15
_search_cache: dict[tuple[str, tuple[str, ...], int], tuple[float, SearchResponse]] = {}


def _result_summary(tool_name: str, data: dict[str, Any]) -> str:
    if tool_name == "get_observations":
        rows = data.get("observations", [])
        geographies = {row.get("geo_iso3") or row.get("geo_name") for row in rows}
        periods = sorted({str(row.get("time_period", "")) for row in rows if row.get("time_period")})
        period = f", {periods[0]}–{periods[-1]}" if periods else ""
        return f"Returned {len(rows)} observations for {len(geographies)} countries{period}."
    if tool_name == "compare_observations":
        return (
            f"Returned {len(data.get('series', []))} series with "
            f"{len(data.get('source_errors', []))} source errors."
        )
    if tool_name == "search_indicators":
        return f"Returned {len(data.get('results', []))} ranked indicators."
    if tool_name == "resolve_geographies":
        return (
            f"Resolved {len(data.get('resolved', []))} geographies; "
            f"{len(data.get('unresolved', []))} unresolved."
        )
    if "items" in data:
        return f"Returned {len(data['items'])} of {data.get('total', len(data['items']))} items."
    return f"{tool_name} completed successfully."


class CompactFastMCP(FastMCP):
    """Return results in both modern structured and broadly compatible text forms."""

    async def call_tool(self, name: str, arguments: dict[str, Any]) -> Any:
        result = await super().call_tool(name, arguments)
        if isinstance(result, tuple) and len(result) == 2 and isinstance(result[1], dict):
            structured = result[1]
            text_result = _result_summary(name, structured) + "\n\n" + json.dumps(
                structured, ensure_ascii=False, separators=(",", ":")
            )
            return CallToolResult(
                content=[TextContent(type="text", text=text_result)],
                structuredContent=structured,
            )
        return result


mcp = CompactFastMCP(
    "Development Indicators MCP",
    instructions=(
        "Search and retrieve official international-development indicators. Start with "
        "search_indicators, inspect get_indicator_metadata, then call get_observations using "
        "the exact source-qualified series_ref. Similar names do not imply comparability. "
        "Always preserve units, multipliers, dimensions, status flags, uncertainty, warnings "
        "and citations. Use FAOSTAT catalogue tools to discover domain/item/element codes."
    ),
    host=os.getenv("MCP_HOST", "127.0.0.1"),
    port=int(os.getenv("MCP_PORT", "8000")),
)
mcp._mcp_server.version = SERVER_VERSION

MAX_COUNTRIES_PER_QUERY = 25
MIN_YEAR = 1800
MAX_YEAR = 2200
MAX_YEAR_SPAN = 150
MAX_OBSERVATIONS_PER_RESULT = 5000


def normalize_metadata_unit(metadata: IndicatorMetadata) -> IndicatorMetadata:
    """Fill common display-name units without discarding the provider representation."""
    if metadata.source_unit is None:
        metadata.source_unit = metadata.unit
    if metadata.unit:
        return metadata
    name = metadata.name.casefold()
    if "annual %" in name or "annual percent" in name or "percent change" in name:
        metadata.unit = "percent"
    elif any(
        pattern in name
        for pattern in (
            "per 100,000 live births",
            "per 100000 live births",
            "per 100 000 live births",
        )
    ):
        metadata.unit = "per 100,000 live births"
    elif "current us$" in name:
        metadata.unit = "current US dollars"
    elif "constant " in name and "us$" in name:
        metadata.unit = "constant US dollars"
    return metadata


def validate_observation_query(
    country_codes: list[str], start_year: int | None, end_year: int | None
) -> list[str]:
    """Validate and normalize the common query envelope before contacting providers."""
    if not country_codes:
        raise ValueError("MISSING_GEOGRAPHY: At least one ISO3 country code is required.")
    if len(country_codes) > MAX_COUNTRIES_PER_QUERY:
        raise ValueError(f"A query may contain at most {MAX_COUNTRIES_PER_QUERY} countries.")
    normalized = [code.strip().upper() for code in country_codes]
    invalid = [code for code in normalized if len(code) != 3 or not code.isalpha()]
    if invalid:
        raise ValueError(
            "INVALID_ISO3: Country codes must be three-letter ISO 3166-1 alpha-3 codes such as GHA or KEN: "
            + ", ".join(invalid)
            + ". Suggested action: run resolve_geographies."
        )
    if len(set(normalized)) != len(normalized):
        raise ValueError("Duplicate country codes are not allowed.")
    for label, year in (("start_year", start_year), ("end_year", end_year)):
        if year is not None and not MIN_YEAR <= year <= MAX_YEAR:
            raise ValueError(f"{label} must be between {MIN_YEAR} and {MAX_YEAR}.")
    if start_year is not None and end_year is not None and start_year > end_year:
        raise ValueError("start_year cannot be later than end_year.")
    if start_year is not None and end_year is not None and end_year - start_year > MAX_YEAR_SPAN:
        raise ValueError(f"A query may span at most {MAX_YEAR_SPAN} years.")
    return normalized


@mcp.tool()
def list_sources(topic: str | None = None) -> SourceListResponse:
    """List supported and planned official data sources and their access characteristics."""
    sources, _ = load_registry()
    selected = sources
    if topic:
        selected = [source for source in sources if topic.casefold() in source.topics]
    searchable = {
        "world_bank",
        "who_gho",
        "unicef",
        "faostat",
        "ilostat",
        "imf",
        "unsd_sdg",
        "unesco_uis",
        "adb",
        "un_population",
    }
    observation_live = {
        "world_bank",
        "who_gho",
        "unicef",
        "faostat",
        "ilostat",
        "imf",
        "unsd_sdg",
        "unesco_uis",
        "oecd",
        "adb",
    }
    for source in selected:
        if source.id in searchable:
            source.index_health = "live"
        elif source.status == "active":
            source.index_health = "limited"
        elif "microdata_catalogue" in source.capabilities:
            source.index_health = "not_applicable"
        if source.id in observation_live:
            source.observation_health = "live_tested"
        elif source.id == "un_population":
            source.observation_health = (
                "available" if UnPopulationAdapter().token else "token_required"
            )
        elif "microdata_catalogue" in source.capabilities:
            source.observation_health = "not_applicable"
    return SourceListResponse(sources=selected, total=len(selected))


@mcp.tool()
def get_source_setup(source_id: str) -> SourceSetupResponse:
    """Explain source access requirements without exposing server secrets."""
    source = next((item for item in load_registry()[0] if item.id == source_id), None)
    if source is None:
        valid = ", ".join(item.id for item in load_registry()[0])
        raise ValueError(f"UNKNOWN_SOURCE: {source_id}. Valid source_ids: {valid}")
    result = SourceSetupResponse(source=source)
    if source_id == "faostat":
        result.server_configured = FaostatTokenProvider().configured
        result.registration_url = "https://www.fao.org/faostat/"
        result.operator_environment_variables = ["FAOSTAT_USER", "FAOSTAT_PASSWORD"]
        result.credential_policy = (
            "Hosted deployments use one server-side service account and request a token only "
            "when a FAOSTAT query arrives. Credentials and tokens are never returned to clients."
        )
    if source_id == "un_population":
        result.server_configured = bool(UnPopulationAdapter().token)
        result.operator_environment_variables = ["UN_POPULATION_TOKEN"]
        result.credential_policy = (
            "The optional portal bearer token remains server-side and is never returned to clients."
        )
    return result


@mcp.tool()
def find_microdata(query: str, country: str | None = None) -> list[dict]:
    """Find relevant public microdata catalogues and state their access conditions."""
    return search_microdata_catalogues(query=query, country=country)


@mcp.tool()
async def search_indicators(
    query: str, source_ids: list[str] | None = None, limit: int = 10
) -> SearchResponse:
    """Rank official indicators; returns match evidence, retrieval health and source failures."""
    all_sources = {source.id for source in load_registry()[0]}
    unknown = sorted(set(source_ids or []) - all_sources)
    if unknown:
        return SearchResponse(
            results=[],
            total=0,
            warnings=[
                "UNKNOWN_SOURCE: "
                + ", ".join(unknown)
                + ". Valid source_ids: "
                + ", ".join(sorted(all_sources))
            ],
        )
    cache_key = (query.casefold().strip(), tuple(sorted(source_ids or [])), limit)
    now = monotonic()
    for key, (created, _) in list(_search_cache.items()):
        if now - created >= SEARCH_CACHE_TTL_SECONDS:
            del _search_cache[key]
    cached = _search_cache.get(cache_key)
    if cached and monotonic() - cached[0] < SEARCH_CACHE_TTL_SECONDS:
        response = cached[1].model_copy(deep=True)
        response.cache_hit = True
        return response
    results: list[IndicatorMetadata] = list(
        search_seed_indicators(query=query, source_ids=source_ids, limit=50)
    )
    searchable = {
        "who_gho": WhoGhoAdapter,
        "unicef": UnicefSdmxAdapter,
        "world_bank": WorldBankIndicatorsAdapter,
        "ilostat": IlostatAdapter,
        "imf": ImfDataMapperAdapter,
        "unsd_sdg": UnsdSdgAdapter,
        "unesco_uis": UnescoUisAdapter,
        "un_population": UnPopulationAdapter,
        "adb": AdbSdmxAdapter,
    }
    selected = [source for source in searchable if not source_ids or source in source_ids]
    live_results = await asyncio.gather(
        *(
            asyncio.wait_for(
                searchable[source]().search_indicators(
                    query=query, limit=limit, **({"dataflow": "all"} if source == "adb" else {})
                ),
                timeout=SEARCH_PROVIDER_TIMEOUT_SECONDS,
            )
            for source in selected
        ),
        return_exceptions=True,
    )
    failures = []
    for source_id, provider_results in zip(selected, live_results, strict=True):
        if isinstance(provider_results, BaseException):
            failures.append(
                SourceError(
                    source_id=source_id,
                    error_code="INDEX_UNAVAILABLE",
                    retryable=True,
                    message=str(provider_results),
                    suggested_action="Retry or search another source.",
                )
            )
        else:
            results.extend(provider_results)
    ranked = rank_indicators(results, query, limit)
    for item in ranked:
        if item.source_id == "un_population":
            item.retrievable = bool(UnPopulationAdapter().token)
            item.retrieval_health = "available" if item.retrievable else "token_required"
        elif item.source_id == "unicef" and item.series_code.startswith("TRGT_"):
            item.retrievable = False
            item.retrieval_health = "metadata_only"
        else:
            item.retrieval_health = "live_tested"
    response = SearchResponse(
        results=ranked,
        total=len(ranked),
        failed_sources=failures,
        cached_at=datetime.now(UTC).isoformat().replace("+00:00", "Z"),
    )
    _search_cache.pop(cache_key, None)
    while len(_search_cache) >= MAX_SEARCH_ENTRIES:
        del _search_cache[next(iter(_search_cache))]
    _search_cache[cache_key] = (monotonic(), response.model_copy(deep=True))
    return response


@mcp.tool()
async def faostat_list_domains(
    limit: int = 50,
    cursor: int = 0,
    group_code: str | None = None,
    status: str | None = None,
    include_archived: bool = False,
) -> CataloguePage:
    """List live FAOSTAT groups and domains available to build source-qualified series."""
    rows = await FaostatAdapter().get_domains()
    if group_code:
        rows = [
            row
            for row in rows
            if str(row.get("group_code", "")).casefold() == group_code.casefold()
        ]
    if status:
        rows = [row for row in rows if str(row.get("status", "")).casefold() == status.casefold()]
    if not include_archived:
        rows = [row for row in rows if "archive" not in str(row.get("status", "")).casefold()]
    limit = max(1, min(limit, 100))
    cursor = max(0, cursor)
    page = rows[cursor : cursor + limit]
    next_cursor = cursor + limit if cursor + limit < len(rows) else None
    return CataloguePage(items=page, total=len(rows), cursor=cursor, next_cursor=next_cursor)


@mcp.tool()
async def faostat_search_dimension(
    dataset: str, dimension: str, query: str, limit: int = 20, cursor: int = 0
) -> CataloguePage:
    """Search a FAOSTAT domain's area, item, element, unit, or other definition table."""
    allowed = {"area", "element", "item", "itemgroup", "year", "flag", "unit"}
    if dimension.casefold() not in allowed:
        raise ValueError("Unsupported FAOSTAT dimension: " + dimension)
    rows = await FaostatAdapter().search_dimension(dataset, dimension, query, 10000)
    limit = max(1, min(limit, 100))
    cursor = max(0, cursor)
    page = rows[cursor : cursor + limit]
    return CataloguePage(
        items=page,
        total=len(rows),
        cursor=cursor,
        next_cursor=cursor + limit if cursor + limit < len(rows) else None,
    )


@mcp.tool()
def resolve_geographies(names_or_codes: list[str]) -> GeographyResolutionResponse:
    """Resolve country names or codes to ISO 3166-1 alpha-3 codes such as GHA and KEN."""
    resolved: list[ResolvedGeography] = []
    unresolved: list[UnresolvedGeography] = []
    for value in names_or_codes:
        country = pycountry.countries.get(alpha_3=value.upper())
        if country is None:
            try:
                country = pycountry.countries.lookup(value)
            except LookupError:
                unresolved.append(
                    UnresolvedGeography(
                        input=value,
                        message=f"Unknown geography: {value}. Use a country name or ISO3 code.",
                    )
                )
                continue
        resolved.append(ResolvedGeography(input=value, iso3=country.alpha_3, name=country.name))
    return GeographyResolutionResponse(resolved=resolved, unresolved=unresolved)


@mcp.tool()
async def get_indicator_metadata(series_ref: str) -> IndicatorMetadata:
    """Retrieve authoritative metadata for a source-qualified series reference."""
    source_id, _, series_code = series_ref.partition(":")
    if source_id == "world_bank" and series_code:
        metadata = await WorldBankIndicatorsAdapter().get_metadata(series_code)
        return normalize_metadata_unit(metadata)
    if source_id == "who_gho" and series_code:
        metadata = await WhoGhoAdapter().get_metadata(series_code)
        return normalize_metadata_unit(metadata)
    if source_id == "unicef" and series_code:
        metadata = await UnicefSdmxAdapter().get_metadata(series_code)
        registered = next(
            (item for item in load_registry()[1] if item.series_ref == series_ref), None
        )
        return normalize_metadata_unit(registered or metadata)
    if source_id == "faostat" and series_code:
        metadata = await FaostatAdapter().get_metadata(series_code)
        registered = next(
            (item for item in load_registry()[1] if item.series_ref == series_ref), None
        )
        return normalize_metadata_unit(registered or metadata)
    if source_id == "imf" and series_code:
        return normalize_metadata_unit(await ImfDataMapperAdapter().get_metadata(series_code))
    if source_id == "ilostat" and series_code:
        return normalize_metadata_unit(await IlostatAdapter().get_metadata(series_code))
    if source_id == "unsd_sdg" and series_code:
        return normalize_metadata_unit(await UnsdSdgAdapter().get_metadata(series_code))
    if source_id == "unesco_uis" and series_code:
        return normalize_metadata_unit(await UnescoUisAdapter().get_metadata(series_code))
    if source_id == "oecd" and series_code:
        return normalize_metadata_unit(await OecdSdmxAdapter().get_metadata(series_code))
    if source_id == "adb" and series_code:
        return normalize_metadata_unit(await AdbSdmxAdapter().get_metadata(series_code))
    if source_id == "un_population" and series_code:
        return normalize_metadata_unit(await UnPopulationAdapter().get_metadata(series_code))
    try:
        return normalize_metadata_unit(indicator_by_ref(series_ref))
    except KeyError as exc:
        raise ValueError(
            f"UNKNOWN_SERIES: {series_ref}. Suggested action: run search_indicators first."
        ) from exc


@mcp.tool()
async def get_observations(
    series_ref: str,
    country_codes: list[str],
    start_year: int | None = None,
    end_year: int | None = None,
    latest_only: bool = False,
    include_original: bool = False,
) -> ObservationResult:
    """Retrieve official observations while retaining metadata, citations and warnings."""
    source_id, _, series_code = series_ref.partition(":")
    if not series_code:
        raise ValueError(
            "UNKNOWN_SERIES: series_ref must contain a source and code separated by ':'. "
            "Suggested action: run search_indicators first."
        )
    adapters = {
        "un_population": UnPopulationAdapter,
        "world_bank": WorldBankIndicatorsAdapter,
        "who_gho": WhoGhoAdapter,
        "unicef": UnicefSdmxAdapter,
        "faostat": FaostatAdapter,
        "imf": ImfDataMapperAdapter,
        "ilostat": IlostatAdapter,
        "unsd_sdg": UnsdSdgAdapter,
        "unesco_uis": UnescoUisAdapter,
        "oecd": OecdSdmxAdapter,
        "adb": AdbSdmxAdapter,
    }
    if source_id not in adapters:
        raise ValueError(
            f"SOURCE_NOT_CONFIGURED: Observation retrieval is not active for '{source_id}'."
        )
    country_codes = validate_observation_query(country_codes, start_year, end_year)
    if source_id in {"world_bank", "faostat"} and (start_year is None) != (end_year is None):
        raise ValueError(f"{source_id} requires both start_year and end_year for a date range.")
    result = await adapters[source_id]().get_observations(
        series_code=series_code,
        country_codes=country_codes,
        start_year=start_year,
        end_year=end_year,
        latest_only=latest_only,
    )
    result.metadata = normalize_metadata_unit(result.metadata)
    for observation in result.observations:
        if observation.unit is None:
            observation.unit = result.metadata.unit
    if len(result.observations) > MAX_OBSERVATIONS_PER_RESULT:
        result.observations = result.observations[:MAX_OBSERVATIONS_PER_RESULT]
        result.warnings.append(
            f"Result truncated to {MAX_OBSERVATIONS_PER_RESULT} observations; narrow the query."
        )
    if not include_original:
        for observation in result.observations:
            observation.original = None
    return result


@mcp.tool()
async def compare_observations(
    series_refs: list[str],
    country_codes: list[str],
    start_year: int | None = None,
    end_year: int | None = None,
    latest_only: bool = False,
    include_original: bool = False,
) -> ComparisonResult:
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
                include_original=include_original,
            )
            for series_ref in series_refs
        ),
        return_exceptions=True,
    )
    successful: list[ObservationResult] = []
    failures: list[SourceError] = []
    for series_ref, result in zip(series_refs, results, strict=True):
        if isinstance(result, BaseException):
            source_id = series_ref.partition(":")[0]
            message = str(result)
            code = "UPSTREAM_404" if "404" in message else "UPSTREAM_ERROR"
            failures.append(
                SourceError(
                    source_id=source_id,
                    series_ref=series_ref,
                    error_code=code,
                    retryable=code != "UPSTREAM_404",
                    message=message,
                    suggested_action="Verify the series with search_indicators and get_indicator_metadata.",
                )
            )
        else:
            successful.append(result)
    units = {result.metadata.unit for result in successful}
    definitions = {result.metadata.description for result in successful}
    observation_units = {
        row.unit for result in successful for row in result.observations if row.unit
    }
    scale_factors = {row.scale_factor for result in successful for row in result.observations}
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
    if failures:
        warnings.append("One or more sources failed; successful series are still returned.")
    return ComparisonResult(
        series=successful, source_errors=failures, comparability_warnings=warnings
    )


def main() -> None:
    transport = os.getenv("MCP_TRANSPORT", "stdio")
    if transport not in {"stdio", "streamable-http"}:
        raise ValueError("MCP_TRANSPORT must be 'stdio' or 'streamable-http'.")
    mcp.run(transport=transport)


if __name__ == "__main__":
    main()
