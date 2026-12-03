import { defineConfig, devices } from "@playwright/test";

// Drives the built UI against the real API on the offline fakes. Build first: `pnpm build`.
export default defineConfig({
  testDir: "e2e",
  timeout: 60_000,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? "github" : "list",
  use: { baseURL: "http://localhost:3000", trace: "off" },
  projects: [
    { name: "desktop", use: { ...devices["Desktop Chrome"] } },
    { name: "phone", use: { ...devices["Pixel 7"] } },
  ],
  webServer: [
    {
      command: "uv run --project ../backend uvicorn rag_pr_gate.api.app:create_app --factory --port 8000",
      url: "http://localhost:8000/health",
      env: { GATE_PROVIDER: "fake", PYDANTIC_AI_NO_BANNER: "1" },
      reuseExistingServer: !process.env.CI,
      timeout: 120_000,
    },
    {
      command: "pnpm start -p 3000",
      url: "http://localhost:3000",
      env: { NEXT_TELEMETRY_DISABLED: "1" },
      reuseExistingServer: !process.env.CI,
      timeout: 60_000,
    },
  ],
});
