# Deployment

The hosted service runs at `https://indicatorsmcp.impactengines.ai/mcp`. Its
Cloudflare architecture is:

```text
MCP client -> Cloudflare Worker -> singleton Container -> Python FastMCP -> official APIs
```

The Worker is an isolated project named `development-data-mcp`; it does not
reuse or overwrite an Impact Engines Pages project.

## Deploy to your Cloudflare account

Cloudflare Containers require a Workers Paid plan. Install Node.js 24 and
Python 3.11, fork or clone the repository, then:

1. Edit the Worker `name` and custom-domain `routes` in `wrangler.jsonc`.
2. Run `npm ci`.
3. Authenticate with `npx wrangler login`.
4. Add any optional credentials with `npx wrangler secret put <NAME>`.
5. Run `npm run deploy`.
6. Verify the root status route and `/mcp` with a real MCP client.

The service does not require provider credentials for its public data sources.
`FAOSTAT_USER`, `FAOSTAT_PASSWORD`, and `UN_POPULATION_TOKEN` enable optional
protected upstream endpoints. Never put these values in source control.

## Deploy with Docker elsewhere

The included Dockerfile is platform-neutral. Run it on any host capable of
keeping an HTTP service online:

```bash
docker build -t development-data-mcp .
docker run --rm -p 8000:8000 \
  -e MCP_TRANSPORT=streamable-http \
  -e MCP_HOST=0.0.0.0 \
  -e MCP_PORT=8000 \
  development-data-mcp
```

Place a TLS-terminating reverse proxy in front of port 8000. Add authentication,
rate limiting, request-size limits, monitoring and audit logging appropriate to
your environment.

## Release verification

Before deployment:

```bash
pip install -e ".[dev]"
ruff check .
pytest
npm ci
npm run typecheck
npx wrangler deploy --dry-run
```

After deployment, verify that the MCP handshake reports the expected package
version, all tools expose output schemas, and at least one public observation
query succeeds. The hosted service should also return a small JSON status
response at its root URL.
