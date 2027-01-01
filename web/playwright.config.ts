import { defineConfig } from "@playwright/test";
import { randomUUID } from "node:crypto";
import { join, resolve } from "node:path";

// Only opt into an already isolated local test server. Never reuse the normal dashboard.
const existing = process.env.JOHN_TEST_URL;
if (existing && !/^http:\/\/127\.0\.0\.1:\d{1,5}\/?$/.test(existing)) {
  throw new Error("JOHN_TEST_URL must point to a loopback test server.");
}
const port = 18847;
const baseURL = existing || `http://127.0.0.1:${port}`;
const home = join("web", "test-results", `instance-${randomUUID()}`);

export default defineConfig({
  testDir: "./tests",
  outputDir: "./test-results/artifacts",
  workers: 1,
  timeout: 45_000,
  expect: { timeout: 10_000 },
  reporter: "list",
  webServer: existing ? undefined : {
    cwd: resolve(__dirname, ".."),
    command: `python -B run.py --no-browser --port ${port} --home "${home}"`,
    url: `${baseURL}/api/info`,
    reuseExistingServer: false,
    timeout: 120_000,
  },
  use: {
    baseURL,
    browserName: "chromium",
    headless: true,
    serviceWorkers: "block",
    reducedMotion: "reduce",
    viewport: { width: 1366, height: 900 },
    launchOptions: {
      executablePath: process.env.JOHN_BROWSER || undefined,
      args: ["--disable-gpu", "--disable-background-networking", "--disable-sync",
        "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1"],
    },
  },
});
