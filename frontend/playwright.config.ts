import { defineConfig } from "@playwright/test";
import path from "node:path";

const root = process.env.LAKEGUARD_E2E_ROOT ?? path.join(process.cwd(), "../var/e2e-results");

export default defineConfig({
  testDir: "./e2e",
  timeout: 120_000,
  expect: { timeout: 30_000 },
  workers: 1,
  outputDir: path.join(root, "test-results"),
  reporter: "list",
  use: {
    baseURL: "http://127.0.0.1:3000",
    channel: "chrome",
    headless: true,
    trace: "off",
  },
});
