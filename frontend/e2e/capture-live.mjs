// Capture the running local workspace. Approval is limited to the guided synthetic fixture.
import { chromium } from "@playwright/test";
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");
const runId = process.argv[process.argv.indexOf("--run-id") + 1];
if (!process.argv.includes("--approve-synthetic") || !/^[0-9a-f-]{36}$/.test(runId ?? "")) {
  throw new Error("Pass --run-id <guided synthetic run UUID> --approve-synthetic.");
}
const output = path.join(root, "docs", "portfolio", "current");
fs.mkdirSync(output, { recursive: true });
const browser = await chromium.launch({ channel: "chrome", headless: true });
const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
const page = await context.newPage();
const base = "http://127.0.0.1:3000";
const get = async (route) => {
  const response = await context.request.get(base + "/api/v1" + route);
  if (!response.ok()) throw new Error("Local API read failed.");
  return response.json();
};
const capture = async (name) => page.screenshot({
  path: path.join(output, name + ".png"), fullPage: true, caret: "initial",
});
const waitForRun = async (id) => {
  for (let n = 0; n < 90; n++) {
    const run = await get("/runs/" + id);
    if (run.status === "SUCCEEDED") return run;
    if (["FAILED", "REJECTED", "CANCELLED"].includes(run.status)) throw new Error("Synthetic run failed.");
    await new Promise((resolve) => setTimeout(resolve, 1000));
  }
  throw new Error("Timed out waiting for the synthetic run.");
};
try {
  await page.goto(base + "/login");
  await page.getByLabel("Bootstrap secret").waitFor();
  await page.waitForTimeout(1000);
  await capture("login-desktop");
  const secret = fs.readFileSync(path.join(root, "var", "bootstrap.secret"), "utf8");
  await page.getByLabel("Bootstrap secret").fill(secret);
  const loginResponse = page.waitForResponse((r) => r.url().endsWith("/api/v1/session") && r.request().method() === "POST");
  await page.getByRole("button", { name: "Open operator session" }).click();
  const csrf = (await (await loginResponse).allHeaders())["x-csrf-token"];
  await page.waitForURL(base + "/");
  const first = await get("/runs/" + runId);
  const dataset = await get("/datasets/" + first.dataset_id);
  if (dataset.name !== "VeriForge synthetic sales") throw new Error("Run is not the guided synthetic dataset.");
  if (first.status !== "SUCCEEDED") {
    const approvals = await get("/approvals");
    const proposal = approvals.items.find((item) => item.run_id === runId);
    if (!proposal || proposal.operations.length !== 1 ||
        proposal.operations[0].type !== "quarantine_by_rule" ||
        proposal.operations[0].rule_id !== "field:customer_id:required") {
      throw new Error("The expected synthetic proposal is not pending.");
    }
    await page.getByRole("link", { name: /approval inbox/i }).first().click();
    const approve = page.getByRole("button", { name: "Approve proposal" });
    await approve.waitFor();
    if (await approve.count() !== 1) throw new Error("Multiple proposals are present. Review manually.");
    await capture("approval-pending-desktop");
    await page.getByLabel(/Decision reason/).fill("Reviewed synthetic missing customer row for release verification");
    await approve.click();
    await page.getByText(/Decision recorded as approved/i).waitFor();
  }
  await waitForRun(runId);
  const result = JSON.parse(execFileSync(path.join(root, "backend", ".venv", "Scripts", "python.exe"),
    ["-m", "veriforge.guided_demo", "--step", "finish"], { cwd: root, encoding: "utf8" }));
  await waitForRun(result.second_run_id);
  const screens = [
    ["overview", "Overview"], ["data-sources", "Data sources"], ["dataset-detail", null],
    ["quality", "Data quality"], ["runs", "Pipeline runs"], ["run-detail", null],
    ["agents", "Agent operations"], ["approvals", "Approval inbox"], ["lakehouse", "Lakehouse"],
    ["audit", "Audit events"], ["settings", "Settings"],
  ];
  for (const [size, viewport] of [["desktop", { width: 1440, height: 900 }], ["mobile", { width: 390, height: 844 }]]) {
    await page.setViewportSize(viewport);
    for (const [name, label] of screens) {
      if (label) {
        if (size === "mobile") await page.getByRole("button", { name: "Open navigation" }).click();
        await page.getByRole("link", { name: label, exact: true }).first().click();
      } else {
        const href = name === "dataset-detail" ? "/datasets/" + first.dataset_id : "/runs/" + runId;
        await page.locator('a[href="' + href + '"]').first().click();
      }
      await page.getByRole("heading", { level: 1 }).first().waitFor();
      if (name === "quality" || name === "agents") {
        await page.locator("#evidence-run").selectOption(runId);
      }
      await page.waitForTimeout(900);
      await capture(name + "-" + size);
      if (name === "lakehouse") {
        await page.getByRole("button", { name: "Compare snapshots" }).click();
        await page.getByText("Delta", { exact: true }).waitFor();
        await capture("lakehouse-comparison-" + size);
      }
    }
  }
  if (csrf) await context.request.delete(base + "/api/v1/session", { headers: { Origin: base, "X-CSRF-Token": csrf } });
  console.log("Captured populated local workspace screens and verified both synthetic runs.");
} finally {
  await browser.close();
}
