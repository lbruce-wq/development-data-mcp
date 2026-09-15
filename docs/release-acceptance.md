# Development Indicators MCP - v0.3 alpha acceptance report

## v0.4 release-candidate polish (15 September 2026)

- Server handshake and Worker status endpoint now advertise `0.4.0`.
- Native structured outputs remain on all 10 tools; fallback text is a compact summary rather
  than a duplicate pretty-printed payload.
- Geography resolution returns partial successes with typed `UNKNOWN_GEOGRAPHY` entries.
- Search providers have a 15-second bounded wait and successful queries are cached for 15
  minutes with `cache_hit` and `cached_at` metadata.
- ILOSTAT discovery exposes normalized annual, quarterly and monthly frequencies.
- FAOSTAT dimension results include `match_score` and `match_reason`.
- Local acceptance: 35 tests, Ruff and TypeScript passed. Hosted acceptance confirmed a
  53-byte summary for four World Bank observations, partial geography resolution, FAOSTAT
  ranking evidence, and ILOSTAT frequency labels.

## Release gate

- Unit/normalization suite: `python -m pytest -q`
- Style/static gate: `python -m ruff check .`
- Live provider suite: `python -m benchmarks.run`
- Hosted gate: initialize `/mcp`, list tools, then exercise representative
  discovery and observation calls against the deployed Cloudflare endpoint.

Verified 14 September 2026:

- 31 unit/normalization and agent-behaviour tests passed.
- Ruff formatting and static checks passed.
- 15 live benchmark checks passed (including canonical indicator discovery).
- Hosted MCP initialized with 10 tools and returned representative observations
  from all 10 active observation connectors: World Bank (1), WHO (3), UNICEF
  (1), FAOSTAT (2), IMF (6), UNSD SDG (8), UNESCO UIS (4), ADB (4), OECD
  (20), and ILOSTAT (84).

## Connector status

| Source | Discovery/metadata | Observations | Live acceptance coverage | Status |
|---|---|---|---|---|
| World Bank Indicators | Live | Live | Population, citation | Active |
| WHO Global Health Observatory | Live | Live | Life expectancy, sex and uncertainty | Active |
| UNICEF Data Warehouse | Live SDMX | Live | Population, multiplier and indicator search | Active |
| FAOSTAT | Live domains/dimensions | Live | Maize production, Uganda/Kenya, units and flags | Active |
| ILOSTAT | Series codes | Live | Unemployment, age/sex/source disaggregation | Active |
| IMF DataMapper | Live catalogue | Live | Real GDP growth, Uganda/Kenya | Active |
| UN Global SDG Database | Live catalogue | Live | Poverty series with SDG dimensions | Active |
| UNESCO UIS | Live catalogue | Live | Education indicator, Uganda | Active |
| OECD Data Explorer | Source-qualified SDMX keys | Live | Financial-markets dataflow, New Zealand | Active |
| ADB Key Indicators | Live dataflow catalogue | Live | Philippines national accounts and multiplier | Active |
| UN Population Data Portal | Public catalogue | Token-gated | Metadata endpoint verified; observation endpoint returns 401 without portal JWT | Experimental |
| DHS / MICS / IPUMS / WB Microdata | Catalogue links | Not applicable | Access conditions and catalogue routing | Discovery only |

## Known boundaries

- Search responses include weighted `match_score`, `match_reason`, `retrievable`,
  `retrieval_health`, per-source failures and invalid-filter warnings. Canonical
  GDP growth, IMF inflation/GDP, ILO unemployment and ADB poverty queries are
  regression targets.
- Core retrieval tools advertise native MCP output schemas. Original provider
  payloads are omitted by default and available with `include_original=true`.
- Multi-source comparisons return successful series alongside typed
  `source_errors` when an independent provider fails.
- FAOSTAT catalogue calls are paginated and exact dimension labels rank first.
- Country names can be converted to ISO3 codes with `resolve_geographies`.

- FAOSTAT definitions are resolved from the selected domain at request time;
  unsupported ISO3 codes produce an explicit error rather than a fabricated map.
- OECD and ADB use explicit source-qualified SDMX dataflow/key references. This
  avoids silently merging similarly named measures from different structures.
- UN Population observations require a portal-issued `UN_POPULATION_TOKEN`.
  The public indicator and location catalogues work without it.
- The hosted alpha is read-only but currently has no client authentication or
  per-client rate limit. Do not promote it as a public production endpoint until
  those controls are added.
