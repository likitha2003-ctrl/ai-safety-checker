import { defineConfig, devices } from "@playwright/test";

// The tests drive the real site: Postgres, a worker and the scripted demo bots, no AI model.
const python = process.env.CHECKER_PYTHON ?? "uv run python";

export default defineConfig({
  testDir: "e2e",
  timeout: 120_000,
  workers: 1,
  retries: process.env.CI ? 1 : 0,
  use: {
    baseURL: "http://127.0.0.1:8190",
    trace: "retain-on-failure",
    // CI installs Playwright's own browser. A laptop can use the Chrome it already has.
    channel: process.env.CI ? undefined : "chrome",
  },
  projects: [
    { name: "desktop", use: { ...devices["Desktop Chrome"], channel: process.env.CI ? undefined : "chrome" } },
    { name: "phone", use: { ...devices["Pixel 7"], channel: process.env.CI ? undefined : "chrome" } },
  ],
  webServer: {
    command: `${python} dev.py --port 8190 --no-claims --data ../.dev-data`,
    cwd: "../backend",
    url: "http://127.0.0.1:8190/healthz",
    timeout: 120_000,
    reuseExistingServer: !process.env.CI,
  },
});
