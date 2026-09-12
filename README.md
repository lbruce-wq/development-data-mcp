# Development Data MCP

A provenance-first Model Context Protocol gateway for official international-development statistics.

The project aims to let AI agents discover and query authoritative indicators across institutions such as the World Bank, UN agencies, FAO, WHO, UNICEF, ILO and the DHS Program through one consistent interface. It preserves definitions, units, dimensions, source codes and citations rather than returning uncited prose.

## Current milestone

The repository contains a working vertical slice:

- remote-capable MCP server using Streamable HTTP, with stdio support for local clients;
- source registry describing APIs, authentication and capabilities;
- normalized indicator and observation schemas;
- live World Bank Indicators, WHO GHO and UNICEF SDMX adapters;
- on-demand FAOSTAT authentication with no background token refresh;
- tools to list sources, search a seed indicator catalogue, inspect metadata and retrieve observations;
- unit tests for normalization and source behaviour.

This is an early prototype, not a production statistical service.

## MCP tools

- `list_sources(topic=None)`
- `get_source_setup(source_id)`
- `search_indicators(query, source_ids=None, limit=10)`
- `get_indicator_metadata(series_ref)`
- `get_observations(series_ref, country_codes, start_year=None, end_year=None, latest_only=False)`
- `compare_observations(series_refs, country_codes, ...)`
- `find_microdata(query, country=None)`

Series references use the form `source_id:series_code`, for example `world_bank:SP.POP.TOTL`.

## Local development

```powershell
py -3.11 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
pytest
development-data-mcp
```

Run the live-source smoke benchmark with:

```powershell
python -m benchmarks.run
```

The FAOSTAT check is skipped until `FAOSTAT_USER` and `FAOSTAT_PASSWORD` are
configured; all public-source checks run without credentials.

The default transport is `stdio`. To run a hosted-style HTTP endpoint:

```powershell
$env:MCP_TRANSPORT = "streamable-http"
$env:MCP_HOST = "127.0.0.1"
$env:MCP_PORT = "8000"
development-data-mcp
```

The MCP endpoint is then exposed at `/mcp`. Production deployment must add HTTPS, authentication, rate limiting and audit logging at the application or gateway layer.

## Cloudflare deployment

The repository includes a Cloudflare Worker and Container configuration. It
routes public HTTPS requests to the same tested Python image; the MCP endpoint
remains `/mcp`. A production deployment should initially use its isolated
`workers.dev` hostname, then attach a custom domain after client verification.

```powershell
npm install
npm run deploy
```

Cloudflare Containers require a Workers paid plan. FAOSTAT credentials, when
configured, must be stored with Wrangler secrets rather than committed.

## Architecture

```text
AI client
   |
Remote MCP gateway
   |
Metadata registry and source router
   |
Provider adapters (REST / SDMX / OData / specialist)
   |
Official publisher APIs
```

Only metadata and modest request caches should be stored locally at first. Observations are retrieved from official sources and returned in a common envelope while preserving the original source identifiers.

## Planned source sequence

1. World Bank Indicators, WHO GHO and UNICEF SDMX (working vertical slices)
2. FAOSTAT observations using the completed on-demand authentication layer
3. Expand the reusable SDMX layer to ILOSTAT and additional UNICEF dataflows
5. UNSD SDG, UN Population and DHS
6. UNESCO, IMF, OECD and ADB
7. Optional humanitarian, trade, microdata-catalogue and geospatial packs

## Safety and statistical integrity

- Values are never invented or inferred by the MCP.
- Similar indicators are not silently merged.
- Provider codes and canonical URLs are retained.
- Observed, survey-estimated, modelled and projected values must be labelled when metadata permits.
- Microdata catalogue discovery does not imply permission to download restricted files.
- Large results should be exported rather than placed directly in model context.

## Licence

Apache-2.0. Upstream data remain subject to each publisher's terms, licences and attribution requirements.
