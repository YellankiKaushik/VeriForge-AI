import { expect, test } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";

test("workspace shows loading, empty and recoverable error states", async ({ page }) => {
  test.setTimeout(180_000);
  const root = process.env.LAKEGUARD_E2E_ROOT;
  if (!root) throw new Error("Run through npm run test:e2e.");
  await page.goto("/login");
  await page.getByLabel("Bootstrap secret").fill(fs.readFileSync(path.join(root, "bootstrap.secret"), "utf8"));
  await page.getByRole("button", { name: "Open operator session" }).click();
  await expect(page).toHaveURL(/\/$/);

  let release = () => {};
  const gate = new Promise<void>((resolve) => { release = resolve; });
  await page.route("**/api/v1/**", async (route) => {
    await gate;
    await route.fulfill({ status: 502, json: {} });
  });
  await page.goto("/");
  try {
    await expect(page.getByRole("status").first()).toBeVisible();
  } finally {
    release();
  }
  await expect(page.getByRole("alert").first()).toContainText("VeriForge returned HTTP 502.");
  await page.unroute("**/api/v1/**");

  await page.route("**/api/v1/**", async (route) => {
    const pathname = new URL(route.request().url()).pathname;
    if (["/api/v1/datasets", "/api/v1/runs", "/api/v1/approvals", "/api/v1/audit"].includes(pathname)) {
      await route.fulfill({ json: { items: [], next_cursor: null } });
    } else {
      await route.continue();
    }
  });
  for (const [route, message] of [
    ["/", "No pipeline runs yet"], ["/datasets", "No datasets registered"],
    ["/runs", "No runs recorded"], ["/quality", "No runs recorded"],
    ["/agents", "No runs recorded"], ["/approvals", "Approval inbox is clear"],
    ["/lakehouse", "No datasets in the catalog"], ["/audit", "No audit events recorded"],
  ]) {
    await page.goto(route);
    await expect(page.getByText(message, { exact: true })).toBeVisible();
  }
  await page.unroute("**/api/v1/**");
  await page.route("**/api/v1/**", (route) => route.fulfill({ status: 502, json: {} }));
  const id = "00000000-0000-0000-0000-000000000000";
  for (const route of ["/", "/datasets", `/datasets/${id}`, "/runs", `/runs/${id}`,
    "/quality", "/agents", "/approvals", "/lakehouse", "/audit", "/settings"]) {
    await page.goto(route);
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    await expect(page.getByRole("alert").first()).toContainText("VeriForge returned HTTP 502.");
  }
  await page.unroute("**/api/v1/**");
  await page.goto("/");
  await expect(page.getByText("Registered datasets")).toBeVisible();
  await expect(page.getByRole("main").getByRole("alert")).toHaveCount(0);
});
