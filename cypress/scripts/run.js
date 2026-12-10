#!/usr/bin/env node
/**
 * Starts the real NexusTrade backend on a free port with a brand-new SQLite database, runs the Cypress spec
 * headless against it, builds the HTML report, then stops the backend.
 *
 *   npm test                        -> self-contained run (needs python3 + the app's requirements)
 *   BASE_URL=http://host:port npm test   -> test an already running instance instead
 *   APP_PYTHON=python3.12 npm test       -> choose the Python interpreter
 */
const { spawn, spawnSync } = require("child_process");
const fs = require("fs");
const http = require("http");
const net = require("net");
const os = require("os");
const path = require("path");

const ROOT = path.resolve(__dirname, "..", "..");           // repository root (app/, frontend/)
const HERE = path.resolve(__dirname, "..");
const PYTHON = process.env.APP_PYTHON || "python3";

function freePort() {
  return new Promise((resolve, reject) => {
    const srv = net.createServer();
    srv.listen(0, "127.0.0.1", () => {
      const { port } = srv.address();
      srv.close(() => resolve(port));
    });
    srv.on("error", reject);
  });
}

function waitReady(url, seconds) {
  const deadline = Date.now() + seconds * 1000;
  return new Promise((resolve, reject) => {
    const attempt = () => {
      http.get(url, (res) => {
        res.resume();
        if (res.statusCode === 200) return resolve();
        retry();
      }).on("error", retry);
    };
    const retry = () => (Date.now() > deadline ? reject(new Error(`backend not ready: ${url}`)) : setTimeout(attempt, 400));
    attempt();
  });
}

async function main() {
  let backend = null;
  let tmp = null;
  let baseUrl = process.env.BASE_URL;

  if (!baseUrl) {
    if (!fs.existsSync(path.join(ROOT, "frontend", "dist", "index.html"))) {
      console.log("frontend/dist missing - building the UI first");
      for (const args of [["install", "--no-audit", "--no-fund"], ["run", "build"]]) {
        const r = spawnSync("npm", args, { cwd: path.join(ROOT, "frontend"), stdio: "inherit" });
        if (r.status !== 0) throw new Error(`npm ${args.join(" ")} failed`);
      }
    }
    const port = await freePort();
    tmp = fs.mkdtempSync(path.join(os.tmpdir(), "nexustrade-cypress-"));
    backend = spawn(PYTHON, ["-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", String(port), "--log-level", "warning"], {
      cwd: ROOT,
      env: { ...process.env, DATABASE_URL: `sqlite:///${path.join(tmp, "test.db")}`, NEXUS_BCRYPT_ROUNDS: "4",
             NEXUS_JWT_SECRET: "cypress-test-secret-0123456789abcdef" },
      stdio: ["ignore", fs.openSync(path.join(tmp, "backend.log"), "w"), fs.openSync(path.join(tmp, "backend.log"), "a")],
    });
    baseUrl = `http://127.0.0.1:${port}`;
    console.log(`Backend starting on ${baseUrl} (fresh database in ${tmp})`);
    await waitReady(`${baseUrl}/api/v1/market/symbols`, 60);
  } else {
    console.log(`Testing the running instance at ${baseUrl}`);
  }

  fs.rmSync(path.join(HERE, "reports"), { recursive: true, force: true });
  const args = ["cypress", "run", "--browser", process.env.CYPRESS_BROWSER || "chrome", "--config", `baseUrl=${baseUrl}`];
  const run = spawnSync("npx", args, { cwd: HERE, stdio: "inherit", env: { ...process.env, CYPRESS_BASE_URL: baseUrl } });

  spawnSync("node", [path.join(__dirname, "report.js")], { cwd: HERE, stdio: "inherit" });

  if (backend) backend.kill("SIGTERM");
  if (tmp) fs.rmSync(tmp, { recursive: true, force: true });
  process.exit(run.status === null ? 1 : run.status);
}

main().catch((e) => {
  console.error(e);
  process.exit(1);
});
