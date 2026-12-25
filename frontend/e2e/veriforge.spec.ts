import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";

async function expectAccessible(page: Page) {
  const result = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]).analyze();
  expect(result.violations.map(({ id, nodes }) => ({ id, targets: nodes.map((node) => node.target) }))).toEqual([]);
}

test("operator registers, reviews and explores a real publication", async ({ page }) => {
  const root = process.env.VERIFORGE_E2E_ROOT;
  if (!root) throw new Error("Run through npm run test:e2e to create an isolated workspace.");
  const fixtures = path.resolve(process.cwd(), "../tests/fixtures");
  const secret = fs.readFileSync(path.join(root, "bootstrap.secret"), "utf8");
  await page.goto("/login");
  await page.getByLabel("Bootstrap secret").fill(secret);
  await page.getByRole("button", { name: "Open operator session" }).click();
  await expect(page).toHaveURL(/\/$/);
  await page.getByRole("link", { name: /data sources/i }).first().click();
  await page.getByLabel("Dataset name").fill("Synthetic browser sales");
  await page.getByLabel("Contract JSON").fill(fs.readFileSync(path.join(fixtures, "sales_contract.json"), "utf8"));
  await page.getByRole("button", { name: "Register dataset" }).click();
  await page.getByRole("link", { name: /Synthetic browser sales/ }).click();
  await page.keyboard.press("Tab");
  await page.locator("#source-file").focus();
  await expect(page.getByLabel("Choose a CSV or JSON file")).toBeFocused();
  await expect(page.locator('label[for="source-file"]')).toHaveCSS("outline-style", "solid");
  await expectAccessible(page);
  await page.locator("#source-file").setInputFiles(path.join(fixtures, "sales_v1.csv"));
  await page.getByRole("button", { name: "Upload and queue run" }).click();
  await expect(page.getByText(/was recorded/)).toBeVisible();
  await page.getByRole("link", { name: /approval inbox/i }).first().click();
  await expect(page.getByText("Proposal revision 1")).toBeVisible();
  await expectAccessible(page);
  if (process.env.VERIFORGE_CAPTURE_SCREENSHOTS === "1") {
    await page.screenshot({ path: path.join(root, "approvals.png"), fullPage: true });
  }
  await page.getByLabel(/Decision reason/).fill("Reviewed synthetic missing customer row");
  await page.getByText("Edit typed operations").click();
  const editor = page.getByLabel("Typed operations for revision 1");
  const operations = JSON.parse(await editor.inputValue()) as Array<Record<string, unknown>>;
  operations[0].op_id = "browser-reviewed-operation";
  await editor.fill(JSON.stringify(operations, null, 2));
  await page.getByRole("button", { name: "Submit edited revision" }).click();
  await expect(page.getByText(/Edited proposal submitted as pending/i)).toBeVisible();
  await expect(page.getByText("Proposal revision 2")).toBeVisible();
  await page.getByLabel(/Decision reason/).fill("Approved the reviewed proposal revision");
  await page.getByRole("button", { name: "Approve proposal" }).click();
  await expect(page.getByText(/Decision recorded as approved/i)).toBeVisible();
  await page.getByRole("link", { name: /^pipeline runs|^runs$/i }).first().click();
  await expect(page.getByRole("row").filter({ hasText: "SUCCEEDED" }).first()).toBeVisible();
  await page.getByLabel("Filter loaded runs by status").selectOption("SUCCEEDED");
  await expect(page.getByRole("row").filter({ hasText: "SUCCEEDED" }).first()).toBeVisible();
  await page.getByLabel("Filter loaded runs by status").selectOption("ALL");
  await page.getByRole("link", { name: /[0-9a-f]{8}-[0-9a-f-]{27}/i }).first().click();
  await expect(page.getByText(/Verified rows|Candidate rows|Quality profile/i).first()).toBeVisible();
  await page.getByRole("link", { name: /lakehouse/i }).first().click();
  await expect(page.getByText(/7 rows/).first()).toBeVisible();
  await expect(page.getByRole("heading", { name: "Sales aggregates" })).toBeVisible();
  await expect(page.getByText("Total 280.00")).toBeVisible();
  await expectAccessible(page);
  if (process.env.VERIFORGE_CAPTURE_SCREENSHOTS === "1") {
    await page.screenshot({ path: path.join(root, "lakehouse.png"), fullPage: true });
    await page.getByRole("link", { name: /overview/i }).first().click();
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    await expect(page.getByText("Registered datasets")).toBeVisible();
    await expect(page.getByText("Completed runs")).toBeVisible();
    await page.screenshot({ path: path.join(root, "overview.png"), fullPage: true });
  }
  await page.getByRole("link", { name: /data quality/i }).first().click();
  await expect(page.getByText("Rule violations")).toBeVisible();
  await page.getByRole("button", { name: "Preview rows" }).click();
  await expect(page.getByRole("table", { name: "Verified snapshot preview" }).getByRole("row")).toHaveCount(6);
  await expectAccessible(page);
  await page.getByRole("link", { name: /agent operations/i }).first().click();
  await expect(page.getByRole("heading", { name: "investigator", exact: true }).first()).toBeVisible();

  await page.getByRole("link", { name: /data sources/i }).first().click();
  await page.getByRole("link", { name: /Synthetic browser sales/ }).click();
  const rejectedSource = fs.readFileSync(path.join(fixtures, "sales_v1.csv"), "utf8").replace("8,,80", "8,,80.01");
  const rejectedPath = path.join(root, "sales-rejected.csv");
  fs.writeFileSync(rejectedPath, rejectedSource);
  await page.locator("#source-file").setInputFiles(rejectedPath);
  await page.getByRole("button", { name: "Upload and queue run" }).click();
  await expect(page.getByText(/was recorded/)).toBeVisible();
  await page.getByRole("link", { name: /approval inbox/i }).first().click();
  await expect(page.getByText("Proposal revision 1")).toBeVisible();
  await page.getByLabel(/Decision reason/).fill("Rejected the second synthetic version");
  await page.getByRole("button", { name: "Reject proposal" }).click();
  await expect(page.getByText(/Decision recorded as rejected/i)).toBeVisible();
  await page.getByRole("link", { name: /lakehouse/i }).first().click();
  await expect(page.getByText("1 snapshots")).toBeVisible();
  await expect(page.getByText("7 rows")).toBeVisible();

  await page.getByRole("link", { name: /data sources/i }).first().click();
  await page.getByRole("link", { name: /Synthetic browser sales/ }).click();
  await page.locator("#source-file").setInputFiles(path.join(fixtures, "sales_v2.csv"));
  await page.getByRole("button", { name: "Upload and queue run" }).click();
  await expect(page.getByText(/was recorded/)).toBeVisible();
  await page.getByRole("link", { name: /^pipeline runs|^runs$/i }).first().click();
  await expect(page.getByRole("row").filter({ hasText: "SUCCEEDED" })).toHaveCount(2);
  await page.getByRole("link", { name: /lakehouse/i }).first().click();
  await expect(page.getByText("Total 370.00")).toBeVisible();
  await expect(page.getByText("Total 280.00")).toBeVisible();
  if (process.env.VERIFORGE_CAPTURE_SCREENSHOTS === "1") {
    await page.screenshot({ path: path.join(root, "lakehouse.png"), fullPage: true });
    await page.getByRole("link", { name: /overview/i }).first().click();
    await expect(page.getByText("Registered datasets")).toBeVisible();
    await page.screenshot({ path: path.join(root, "overview.png"), fullPage: true });
  }
});
