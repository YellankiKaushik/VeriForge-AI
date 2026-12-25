import { expect, test } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";

test("capture sign-in visual review", async ({ page }) => {
  test.skip(process.env.VERIFORGE_VISUAL_PHASE !== "after", "Visual capture is opt in.");
  const output = path.resolve(process.cwd(), "../var/visual-review/after");
  fs.mkdirSync(output, { recursive: true });
  await page.goto("/login");
  await expect(page.getByRole("heading", { name: "Operator sign in" })).toBeVisible();
  await expect(page).toHaveTitle(/VeriForge AI/);
  await expect(page.getByRole("link", { name: "VeriForge AI home" })).toBeVisible();
  await page.waitForLoadState("networkidle");
  for (const viewport of [{ width: 1440, height: 900 }, { width: 1280, height: 800 }, { width: 390, height: 844 }]) {
    await page.setViewportSize(viewport);
    await expect(page).toHaveScreenshot(`login-${viewport.width}.png`, {
      fullPage: true, animations: "disabled", caret: "initial",
    });
    await page.screenshot({ path: path.join(output, `login-${viewport.width}.png`), fullPage: true });
  }
});

test("capture workspace visual review", async ({ page }) => {
  test.setTimeout(600_000);
  const phase = process.env.VERIFORGE_VISUAL_PHASE;
  test.skip(!phase, "Visual capture is opt in.");
  const root = process.env.VERIFORGE_E2E_ROOT!;
  const output = path.resolve(process.cwd(), "../var/visual-review", phase!);
  fs.mkdirSync(output, { recursive: true });
  const secret = fs.readFileSync(path.join(root, "bootstrap.secret"), "utf8");
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/login");
  await page.waitForLoadState("networkidle");
  await page.screenshot({ path: path.join(output, "login.png"), fullPage: true });
  if (phase === "before") {
    for (const [name, route] of [["overview", "/"], ["datasets", "/datasets"], ["runs", "/runs"], ["quality", "/quality"], ["agents", "/agents"], ["approvals", "/approvals"], ["lakehouse", "/lakehouse"], ["audit", "/audit"], ["settings", "/settings"]]) {
      await page.goto(route);
      await page.waitForLoadState("networkidle");
      await page.screenshot({ path: path.join(output, `${name}-1440.png`), fullPage: true });
    }
    return;
  }
  await page.getByLabel("Bootstrap secret").fill(secret);
  await page.getByRole("button", { name: "Open operator session" }).click();
  await expect(page).toHaveURL(/\/$/);
  await expect(page.getByRole("button", { name: "Sign out" })).toBeVisible();
  await page.getByRole("link", { name: /data sources/i }).first().click();
  await page.getByLabel("Dataset name").fill("Synthetic review sales");
  await page.getByLabel("Contract JSON").fill(fs.readFileSync(path.resolve(process.cwd(), "../tests/fixtures/sales_contract.json"), "utf8"));
  await page.getByRole("button", { name: "Register dataset" }).click();
  await page.getByRole("link", { name: /Synthetic review sales/ }).click();
  await page.locator("#source-file").setInputFiles(path.resolve(process.cwd(), "../tests/fixtures/sales_v1.csv"));
  await page.getByRole("button", { name: "Upload and queue run" }).click();
  await expect(page.getByText(/was recorded/)).toBeVisible();
  await page.getByRole("link", { name: /approval inbox/i }).first().click();
  await expect(page.getByText("Proposal revision 1")).toBeVisible();
  for (const width of [1440, 1280, 390]) {
    await page.setViewportSize({ width, height: width === 390 ? 844 : width === 1280 ? 800 : 900 });
    await page.evaluate(() => window.scrollTo(0, 0));
    await page.screenshot({ path: path.join(output, `approvals-${width}.png`), fullPage: true });
  }
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.getByLabel(/Decision reason/).fill("Synthetic review");
  await page.getByRole("button", { name: "Approve proposal" }).click();
  await expect(page.getByText(/Decision recorded as approved/i)).toBeVisible();
  await page.getByRole("link", { name: "Pipeline runs", exact: true }).first().click();
  await expect(page.getByRole("row").filter({ hasText: "Synthetic review sales" })
    .filter({ hasText: "SUCCEEDED" })).toHaveCount(1);
  await page.getByRole("link", { name: "Data sources", exact: true }).first().click();
  await page.getByRole("link", { name: /Synthetic review sales/ }).click();
  await page.locator("#source-file").setInputFiles(path.resolve(process.cwd(), "../tests/fixtures/sales_v2.csv"));
  await page.getByRole("button", { name: "Upload and queue run" }).click();
  await expect(page.getByText(/was recorded/)).toBeVisible();
  await page.getByRole("link", { name: /^pipeline runs|^runs$/i }).first().click();
  await expect(page.getByRole("row").filter({ hasText: "Synthetic review sales" })
    .filter({ hasText: "SUCCEEDED" })).toHaveCount(2);
  const routes = [
    ["overview", "Overview", "Registered datasets"], ["datasets", "Data sources", "Synthetic review sales"],
    ["dataset", "Synthetic review sales", "Upload a source file"], ["runs", "Pipeline runs", "Recent activity"],
    ["run", "", "Quality and agent report"], ["quality", "Data quality", "Rule violations"],
    ["agents", "Agent operations", "investigator"], ["lakehouse", "Lakehouse", "Sales aggregates"],
    ["audit", "Audit events", "Recorded actions"], ["settings", "Settings", "Rules only"],
  ];
  for (const viewport of [{ width: 1440, height: 900 }, { width: 1280, height: 800 }, { width: 390, height: 844 }]) {
    // The local API limits reads per minute. Let its window reset between reviews.
    if (viewport.width !== 1440) await page.waitForTimeout(65_000);
    await page.setViewportSize(viewport);
    for (const [name, label, content] of routes) {
      if (name === "dataset") await page.getByRole("link", { name: /Synthetic review sales/ }).first().click();
      else if (name === "run") await page.getByRole("row").filter({ hasText: "Synthetic review sales" })
        .first().getByRole("link").first().click();
      else {
        if (viewport.width < 1024) await page.getByRole("button", { name: "Open navigation" }).click();
        await page.getByRole("navigation", { name: "Primary" }).getByRole("link", { name: label, exact: true }).click();
      }
      const heading = name === "run" ? /^Run / : name === "lakehouse" ? "Lakehouse explorer" : name === "settings" ? "Settings & health" : label;
      await expect(page.getByRole("heading", { level: 1, name: heading, exact: name !== "run" })).toBeVisible();
      await expect(page.getByText(content, { exact: true }).first()).toBeVisible();
      await expect(page.getByRole("status").filter({ hasText: /^(Loading|Reading|Checking)/ })).toHaveCount(0);
      await expect(page.getByRole("button", { name: "Sign out" })).toBeVisible();
      if (name === "lakehouse") {
        await page.getByRole("button", { name: "Compare snapshots" }).click();
        await expect(page.getByText("Delta", { exact: true })).toBeVisible();
      }
      if (name === "quality") {
        await page.getByRole("button", { name: "Preview rows" }).click();
        await expect(page.getByRole("table", { name: "Verified snapshot preview" })).toBeVisible();
      }
      await page.waitForLoadState("networkidle");
      await page.evaluate(() => window.scrollTo(0, 0));
      const width = await page.evaluate(() => ({ scroll: document.documentElement.scrollWidth, client: document.documentElement.clientWidth }));
      expect(width.scroll, `${name} at ${viewport.width} must fit viewport`).toBeLessThanOrEqual(width.client);
      if (name !== "approvals") await page.screenshot({ path: path.join(output, `${name}-${viewport.width}.png`), fullPage: true });
    }
  }
});
