const { spawn } = require("node:child_process");
const { randomBytes } = require("node:crypto");
const fs = require("node:fs");
const path = require("node:path");
const { setTimeout: delay } = require("node:timers/promises");

function resolvePython(env = process.env) {
  if (env.RYNDAI_PYTHON && fs.existsSync(env.RYNDAI_PYTHON)) {
    return env.RYNDAI_PYTHON;
  }
  const localAppData = env.LOCALAPPDATA;
  if (localAppData) {
    const winPy = path.join(
      localAppData,
      "Programs",
      "Python",
      "Python312",
      "python.exe",
    );
    if (fs.existsSync(winPy)) return winPy;
  }
  return process.platform === "win32" ? "python.exe" : "python3";
}

function backendEnvironment(env) {
  const allowed = new Set([
    "PATH",
    "SYSTEMROOT",
    "WINDIR",
    "LOCALAPPDATA",
    "APPDATA",
    "USERPROFILE",
    "HOME",
    "TMP",
    "TEMP",
    "TMPDIR",
    "LANG",
    "RYNDAI_LOCAL_ONLY",
    "RYNDAI_DAILY_COST_LIMIT_USD",
    "RYNDAI_DATA_DIR",
  ]);
  const child = Object.fromEntries(
    Object.entries(env).filter(([key]) => allowed.has(key.toUpperCase())),
  );
  if (env.RYNDAI_DB_URL?.startsWith("sqlite+aiosqlite:///"))
    child.RYNDAI_DB_URL = env.RYNDAI_DB_URL;
  return child;
}

class BackendBridge {
  constructor({
    port = 8765,
    cwd = path.join(__dirname, ".."),
    pythonPath = resolvePython(),
    token = randomBytes(24).toString("hex"),
  } = {}) {
    this.host = "127.0.0.1";
    this.port = port;
    this.cwd = cwd;
    this.pythonPath = pythonPath;
    this.token = token;
    this.child = null;
  }

  get baseUrl() {
    return `http://${this.host}:${this.port}`;
  }

  start() {
    if (this.child) return;
    const child = spawn(this.pythonPath, ["-m", "backend.main"], {
      cwd: this.cwd,
      shell: false,
      windowsHide: true,
      stdio: "ignore",
      env: {
        ...backendEnvironment(process.env),
        RYNDAI_HOST: this.host,
        RYNDAI_PORT: String(this.port),
        RYNDAI_SESSION_TOKEN: this.token,
      },
    });
    this.child = child;
    const closed = () => {
      if (this.child === child) this.child = null;
    };
    child.once("error", closed);
    child.once("exit", closed);
  }

  async waitUntilReady(timeoutMs = 8000) {
    const child = this.child;
    const deadline = Date.now() + timeoutMs;
    while (Date.now() < deadline) {
      if (!child || this.child !== child)
        throw Error("RYNDAI backend stopped during startup.");
      try {
        const res = await fetch(`${this.baseUrl}/api/v1/health`, {
          signal: AbortSignal.timeout(Math.max(1, deadline - Date.now())),
          redirect: "error",
        });
        if (res.ok) {
          const health = await res.json();
          if (
            health.service === "ryndai-backend" &&
            health.status === "ok" &&
            child === this.child
          )
            return health;
        }
      } catch {
        // Backend is still starting up.
      }
      await delay(150);
    }
    throw new Error("RYNDAI Python backend did not become ready in time.");
  }

  async request(endpoint, { method = "GET", body } = {}) {
    const headers = {
      Authorization: `Bearer ${this.token}`,
      "Content-Type": "application/json",
    };
    const res = await fetch(`${this.baseUrl}${endpoint}`, {
      redirect: "error",
      method,
      headers,
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
    if (!res.ok) {
      throw new Error(`Backend request failed (${res.status})`);
    }
    return res.json();
  }

  stop() {
    if (this.child) {
      this.child.kill();
      this.child = null;
    }
  }
}

module.exports = { BackendBridge, resolvePython, backendEnvironment };
