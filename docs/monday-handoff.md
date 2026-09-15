# Monday handoff — 14 September 2026

## Current milestone

- Local Python/FastMCP server works over stdio and Streamable HTTP.
- Live adapters: World Bank Indicators, WHO GHO, UNICEF SDMX and FAOSTAT.
- FAOSTAT on-demand authentication and observation retrieval are deployed and live-tested.
- Cross-source comparisons preserve series identity, multipliers, definitions and citations.
- Microdata discovery covers DHS, MICS, IPUMS and the World Bank Microdata Library.
- Docker image and the new `development-data-mcp` Cloudflare Worker wrapper build locally.
- The Cloudflare Worker and container are live at `development-data-mcp.lbruce-2ff.workers.dev`.

## Needed from Lachlan

1. Confirm `data.impactengines.ai` as the public custom domain after final alpha hardening.
2. Confirm the GitHub organisation/account, repository name and public visibility for the open-source release.

## Safe next actions once supplied

1. Expand FAOSTAT country and indicator discovery beyond the initial maize-production slice.
2. Attach `data.impactengines.ai` only after final alpha hardening.
3. Add authentication/rate limiting before promoting the endpoint beyond a low-capacity alpha.

## Communication

The reviewed draft announcement is in `docs/blog-draft.md`. Send it to Lachlan with this checklist at 11:00am Australia/Brisbane on Monday. Do not publish it automatically.
