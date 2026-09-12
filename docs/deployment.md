# Deployment

## Local verification

The Python service has been verified in three ways:

1. unit tests and linting;
2. live upstream queries to World Bank, WHO and UNICEF;
3. a real Streamable HTTP MCP client session that initialized the server,
   listed all seven tools, and called `list_sources` successfully.

The Docker image and Cloudflare Worker wrapper also build successfully.

## Cloudflare architecture

```text
MCP client -> Cloudflare Worker -> singleton Container -> Python FastMCP -> official APIs
```

The Worker is deliberately a newly named project, `development-data-mcp`. It
does not reuse or overwrite an existing Impact Engines Pages project.

## Current account prerequisite

Cloudflare Containers require Workers Paid. The deployment credential must also
be authorised for the Containers API in addition to Workers scripts and Durable
Objects. The current Impact Engines token can upload the Worker but receives a
403 response from `/containers/me`, so no usable public route has yet been
published.

Once the plan and token permission are enabled:

```powershell
npm run deploy
```

After the `workers.dev` endpoint passes an MCP client test, attach
`data.impactengines.ai` as the custom domain. Authentication and rate limiting
should be added before describing the service as production-ready; a temporary
public alpha may remain read-only and deliberately low-capacity.
