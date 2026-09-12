import { Container } from "@cloudflare/containers";

interface Env {
  MCP_CONTAINER: DurableObjectNamespace<DevelopmentDataContainer>;
}

export class DevelopmentDataContainer extends Container<Env> {
  defaultPort = 8000;
  sleepAfter = "10m";
}

export default {
  async fetch(request: Request, env: Env): Promise<Response> {
    const url = new URL(request.url);
    if (url.pathname === "/") {
      return Response.json({
        name: "Development Data MCP",
        status: "alpha",
        mcp_endpoint: "/mcp",
        sources: ["world_bank", "who_gho", "unicef", "faostat"],
      });
    }
    const id = env.MCP_CONTAINER.idFromName("development-data-mcp");
    return env.MCP_CONTAINER.get(id).fetch(request);
  },
} satisfies ExportedHandler<Env>;
