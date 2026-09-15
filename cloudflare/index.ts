import { Container } from "@cloudflare/containers";
import { env as workerEnv } from "cloudflare:workers";

interface Env {
  MCP_CONTAINER: DurableObjectNamespace<DevelopmentDataContainer>;
  FAOSTAT_USER: string;
  FAOSTAT_PASSWORD: string;
}

export class DevelopmentDataContainer extends Container<Env> {
  defaultPort = 8000;
  sleepAfter = "10m";
  envVars = {
    FAOSTAT_USER: (workerEnv as unknown as Env).FAOSTAT_USER,
    FAOSTAT_PASSWORD: (workerEnv as unknown as Env).FAOSTAT_PASSWORD,
  };
}

export default {
  async fetch(request: Request, env: Env): Promise<Response> {
    const url = new URL(request.url);
    if (url.pathname === "/") {
      return Response.json({
        name: "Development Indicators MCP",
        version: "0.4.0",
        status: "release-candidate",
        mcp_endpoint: "/mcp",
        sources: [
          "world_bank", "who_gho", "unicef", "faostat", "ilostat", "imf",
          "unsd_sdg", "unesco_uis", "oecd", "adb", "un_population"
        ],
      });
    }
    const id = env.MCP_CONTAINER.idFromName("development-indicators-mcp-v10");
    return env.MCP_CONTAINER.get(id).fetch(request);
  },
} satisfies ExportedHandler<Env>;
