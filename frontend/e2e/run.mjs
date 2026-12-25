import { spawn, spawnSync } from "node:child_process";
import { randomUUID } from "node:crypto";
import fs from "node:fs";
import net from "node:net";
import path from "node:path";
import { fileURLToPath } from "node:url";

const frontend = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const repo = path.resolve(frontend, "..");
const root = path.join(repo, "var", "e2e", randomUUID());
const python = process.env.VERIFORGE_E2E_PYTHON ?? path.join(repo, "backend", ".venv", "Scripts", "python.exe");
const providerOutage = process.env.VERIFORGE_E2E_PROVIDER_OUTAGE === "1";

async function createClosedLoopbackPort() {
  const server = net.createServer();
  await new Promise((resolve, reject) => {
    server.once("error", reject);
    server.listen(0, "127.0.0.1", resolve);
  });
  const address = server.address();
  if (!address || typeof address === "string") throw new Error("Could not allocate an IPv4 loopback port.");
  const port = address.port;
  await new Promise((resolve, reject) => server.close((error) => error ? reject(error) : resolve()));
  await new Promise((resolve, reject) => {
    const socket = net.createConnection({ host: "127.0.0.1", port });
    socket.once("connect", () => { socket.destroy(); reject(new Error("Allocated outage endpoint unexpectedly accepted a connection.")); });
    socket.once("error", (error) => error.code === "ECONNREFUSED" ? resolve() : reject(error));
  });
  return port;
}

const outagePort = providerOutage ? await createClosedLoopbackPort() : undefined;
const env = { ...process.env, VERIFORGE_DATA_DIR: root, VERIFORGE_E2E_ROOT: root,
  VERIFORGE_BIND_HOST: "127.0.0.1", VERIFORGE_API_PORT: "8000",
  VERIFORGE_ALLOWED_ORIGIN: "http://127.0.0.1:3000",
  VERIFORGE_AGENT_PROVIDER: providerOutage ? "ollama" : "rules",
  VERIFORGE_AGENT_TIMEOUT_SECONDS: providerOutage ? "2" : process.env.VERIFORGE_AGENT_TIMEOUT_SECONDS ?? "30",
  ...(providerOutage ? {
    VERIFORGE_OLLAMA_MODEL: "veriforge-outage-test",
    VERIFORGE_OLLAMA_BASE_URL: `http://127.0.0.1:${outagePort}`,
  } : {}) };
fs.mkdirSync(root, { recursive: true });
const initialized = spawnSync(python, ["-m", "veriforge.cli", "init", "--data-dir", root],
  { cwd: path.join(repo, "backend"), env, stdio: "inherit" });
if (initialized.status !== 0) process.exit(initialized.status ?? 1);

const children = [];
function start(name, command, args, cwd) {
  const log = fs.openSync(path.join(root, `${name}.log`), "a");
  const child = spawn(command, args, { cwd, env, stdio: ["ignore", log, log], windowsHide: true });
  fs.closeSync(log);
  children.push({ name, child });
  return child;
}
async function waitFor(url) {
  const deadline = Date.now() + 120_000;
  while (Date.now() < deadline) {
    try { if ((await fetch(url)).ok) return; } catch { /* service starting */ }
    await new Promise((resolve) => setTimeout(resolve, 500));
  }
  throw new Error(`Service did not become ready at ${url}`);
}
let code = 1;
try {
  start("api", python, ["-m", "uvicorn", "veriforge.api.app:app", "--host", "127.0.0.1", "--port", "8000"], path.join(repo, "backend"));
  start("worker", python, ["-m", "veriforge.worker"], path.join(repo, "backend"));
  start("web", process.execPath, [path.join(frontend, "node_modules", "next", "dist", "bin", "next"), "dev", "--hostname", "127.0.0.1", "--port", "3000"], frontend);
  await waitFor("http://127.0.0.1:8000/health/live");
  await waitFor("http://127.0.0.1:3000/login");
  const result = spawnSync(process.execPath, [path.join(frontend, "node_modules", "@playwright", "test", "cli.js"), "test", ...process.argv.slice(2)],
    { cwd: frontend, env, stdio: "inherit" });
  code = result.status ?? 1;
} finally {
  const worker = children.find((entry) => entry.name === "worker")?.child;
  if (worker && worker.exitCode === null) {
    fs.mkdirSync(path.join(root, "runtime"), { recursive: true });
    fs.writeFileSync(path.join(root, "runtime", "worker-stop.request"), "stop");
    await Promise.race([new Promise((resolve) => worker.once("exit", resolve)),
      new Promise((resolve) => setTimeout(resolve, 180_000).unref())]);
  }
  for (const { name, child } of children) if (name !== "worker" && child.exitCode === null) child.kill();
  console.log(`E2E evidence directory ${root}`);
}
process.exit(code);
