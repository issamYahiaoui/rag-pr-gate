import { Container, getContainer } from "@cloudflare/containers";

interface Env {
  API: DurableObjectNamespace<GatekeeperApi>;
  GATE_PROVIDER: string;
  WEB_ORIGIN: string;
}

/** The backend image from backend/Dockerfile. One warm instance serves the demo. */
export class GatekeeperApi extends Container<Env> {
  defaultPort = 8000;
  sleepAfter = "15m";
  pingEndpoint = "container/health";

  constructor(ctx: DurableObjectState<Env>, env: Env) {
    super(ctx, env);
    this.envVars = {
      GATE_PROVIDER: env.GATE_PROVIDER,
      GATE_QDRANT_URL: ":memory:",
      GATE_CORS_ORIGINS: JSON.stringify([env.WEB_ORIGIN]),
      // Public limits: per-visitor rate keyed on the address Cloudflare reports, and no URL
      // ingestion, so no visitor can make the server fetch an address or change the shared index.
      GATE_CLIENT_IP_HEADER: "cf-connecting-ip",
      GATE_RATE_LIMIT_PER_MINUTE: "60",
      GATE_INGEST_ENABLED: "false",
      // Only spent if GATE_PROVIDER is ever switched to a real provider: a hard monthly cap.
      GATE_MONTHLY_BUDGET_USD: "5",
    };
  }
}

export default {
  async fetch(request: Request, env: Env): Promise<Response> {
    return getContainer(env.API, "main").fetch(request);
  },
} satisfies ExportedHandler<Env>;
