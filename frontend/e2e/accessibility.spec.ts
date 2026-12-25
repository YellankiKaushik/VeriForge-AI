import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";

test("workspace screens support accessible navigation", async ({ page }) => {
  const root = process.env.VERIFORGE_E2E_ROOT;
  if (!root) throw new Error("Run through npm run test:e2e.");
  await page.goto("/login");
  const loginScan = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]).analyze();
  const findings = loginScan.violations.map(({ id, nodes }) => ({ route: "/login", id, targets: nodes.map((node) => node.target) }));
  await page.getByLabel("Bootstrap secret").fill(fs.readFileSync(path.join(root, "bootstrap.secret"), "utf8"));
  await page.getByRole("button", { name: "Open operator session" }).click();
  await expect(page).toHaveURL(/\/$/);
  for (const route of ["/", "/datasets", "/runs", "/quality", "/agents", "/approvals", "/lakehouse", "/audit", "/settings"]) {
    await page.goto(route);
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    const scan = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]).analyze();
    findings.push(...scan.violations.map(({ id, nodes }) => ({ route, id, targets: nodes.map((node) => node.target) })));
  }
  expect(findings).toEqual([]);
  await page.setViewportSize({ width: 390, height: 844 });
  const open = page.getByRole("button", { name: "Open navigation" });
  await open.click();
  await expect(page.getByRole("dialog", { name: "Navigation" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Close navigation" })).toBeFocused();
  await page.keyboard.press("Escape");
  await expect(open).toBeFocused();
  await expect(page.getByRole("dialog", { name: "Navigation" })).toHaveCount(0);
});
