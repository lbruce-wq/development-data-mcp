# Monday handoff — 14 September 2026

## Current milestone

- Local Python/FastMCP server works over stdio and Streamable HTTP.
- Live adapters: World Bank Indicators, WHO GHO and UNICEF SDMX.
- FAOSTAT retrieval and on-demand token handling are implemented but need real credentials for a live test.
- Cross-source comparisons preserve series identity, multipliers, definitions and citations.
- Microdata discovery covers DHS, MICS, IPUMS and the World Bank Microdata Library.
- Docker image and the new `development-data-mcp` Cloudflare Worker wrapper build locally.
- Actual Cloudflare deployment is blocked by the account plan and Containers permission.

## Needed from Lachlan

1. Enable Cloudflare Workers Paid on the Impact Engines account (US$5/month minimum).
2. Create or update a Cloudflare API token with Workers Scripts, Durable Objects and Containers edit permissions.
3. Confirm `data.impactengines.ai` as the public custom domain after the workers.dev smoke test succeeds.
4. Create a FAOSTAT account suitable for the hosted service and provide its username/password securely, or set `FAOSTAT_USER` and `FAOSTAT_PASSWORD` directly as deployment secrets.
5. Confirm the GitHub organisation/account, repository name and public visibility for the open-source release.

## Safe next actions once supplied

1. Deploy the isolated Worker and container.
2. Store FAOSTAT credentials as encrypted Cloudflare secrets, never in Git.
3. Test `/mcp` with a real remote MCP client and run the live benchmark.
4. Attach `data.impactengines.ai` only after the workers.dev endpoint passes.
5. Add authentication/rate limiting before promoting the endpoint beyond a low-capacity alpha.

## Communication

The reviewed draft announcement is in `docs/blog-draft.md`. Send it to Lachlan with this checklist at 11:00am Australia/Brisbane on Monday. Do not publish it automatically.
