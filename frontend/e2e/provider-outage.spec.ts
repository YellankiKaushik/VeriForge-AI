import { expect, test } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";

test.skip(
  process.env.VERIFORGE_E2E_PROVIDER_OUTAGE !== "1",
  "Run with VERIFORGE_E2E_PROVIDER_OUTAGE=1 to exercise the provider outage workflow.",
);

test("reports an unreachable model provider and labels deterministic rules fallback", async ({ page }) => {
  const root = process.env.VERIFORGE_E2E_ROOT;
  if (!root) throw new Error("The E2E runner did not provide its isolated data root.");
  const fixtures = path.resolve(process.cwd(), "../tests/fixtures");
  const secret = fs.readFileSync(path.join(root, "bootstrap.secret"), "utf8");
  await page.goto("/login");
  await page.getByLabel("Bootstrap secret").fill(secret);
  await page.getByRole("button", { name: "Open operator session" }).click();
  await expect(page).toHaveURL(/\/$/);

  await page.getByRole("link", { name: /settings/i }).first().click();
  await expect(page.getByText("Availability not checked", { exact: true })).toBeVisible();
  await expect(page.getByText("No connection check or model call has been performed by this health request.")).toBeVisible();
  await expect(page.getByText("Configured model: veriforge-outage-test")).toBeVisible();

  await page.getByRole("link", { name: /data sources/i }).first().click();
  await page.getByLabel("Dataset name").fill("Synthetic provider outage");
  await page.getByLabel("Contract JSON").fill(fs.readFileSync(path.join(fixtures, "sales_contract.json"), "utf8"));
  await page.getByRole("button", { name: "Register dataset" }).click();
  await page.getByRole("link", { name: /Synthetic provider outage/ }).click();
  await page.locator("#source-file").setInputFiles(path.join(fixtures, "sales_v1.csv"));
  await page.getByRole("button", { name: "Upload and queue run" }).click();
  await expect(page.getByText(/was recorded/)).toBeVisible();

  await page.getByRole("link", { name: /approval inbox/i }).first().click();
  await expect(page.getByText("Proposal revision 1")).toBeVisible();
  await page.getByLabel(/Decision reason/).fill("Approved the synthetic proposal after provider outage fallback");
  await page.getByRole("button", { name: "Approve proposal" }).click();
  await expect(page.getByText(/Decision recorded as approved/i)).toBeVisible();
  await page.getByRole("link", { name: /^pipeline runs|^runs$/i }).first().click();
  await expect(page.getByRole("row").filter({ hasText: "SUCCEEDED" }).first()).toBeVisible({ timeout: 120_000 });

  await page.getByRole("link", { name: /agent operations/i }).first().click();
  await expect(page.getByText("Deterministic rules fallback used")).toBeVisible({ timeout: 120_000 });
  await expect(page.getByText("No successful model response is recorded for this workflow; the role results below came from the rules provider.")).toBeVisible();
  await expect(page.getByText("ollama", { exact: true }).first()).toBeVisible();
  await expect(page.getByText("FAILED", { exact: true })).toBeVisible();
  await expect(page.getByText("rules", { exact: true }).first()).toBeVisible();
  await expect(page.getByText("SUCCESS", { exact: true }).first()).toBeVisible();
});
