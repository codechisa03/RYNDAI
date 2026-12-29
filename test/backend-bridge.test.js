const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const {
  BackendBridge,
  resolvePython,
  backendEnvironment,
} = require("../app/backend-bridge");

test("the loopback process receives no provider secrets or interpreter hooks", () => {
  const child = backendEnvironment({
    OPENAI_API_KEY: "synthetic",
    CUSTOM_SECRET: "synthetic",
    PYTHONPATH: "untrusted",
    LOCALAPPDATA: "local",
    RYNDAI_LOCAL_ONLY: "true",
  });
  assert.deepEqual(child, { LOCALAPPDATA: "local", RYNDAI_LOCAL_ONLY: "true" });
});

test("BackendBridge constructs loopback URL and unique session token", () => {
  const b1 = new BackendBridge({ port: 9876 });
  const b2 = new BackendBridge({ port: 9876 });
  assert.equal(b1.baseUrl, "http://127.0.0.1:9876");
  assert.notEqual(b1.token, b2.token);
  assert.ok(b1.token.length >= 32);
});

test("BackendBridge spawns Python FastAPI backend and completes authenticated health + settings roundtrip", async () => {
  const py = resolvePython();
  if (!fs.existsSync(py)) return;

  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), "ryndai-bridge-"));
  const dbPath = path.join(tmpDir, "bridge.db").replace(/\\/g, "/");
  const prevDbUrl = process.env.RYNDAI_DB_URL;
  process.env.RYNDAI_DB_URL = `sqlite+aiosqlite:///${dbPath}`;

  const bridge = new BackendBridge({ port: 18765 });
  try {
    bridge.start();
    const health = await bridge.waitUntilReady(15000);
    assert.equal(health.status, "ok");
    assert.equal(health.service, "ryndai-backend");

    const updated = await bridge.request("/api/v1/settings", {
      method: "PUT",
      body: { values: { theme: "dark" }, category: "appearance" },
    });
    assert.deepEqual(updated.updated, ["theme"]);

    const fetched = await bridge.request("/api/v1/settings");
    assert.equal(fetched.settings.theme, "dark");
  } finally {
    bridge.stop();
    if (prevDbUrl === undefined) delete process.env.RYNDAI_DB_URL;
    else process.env.RYNDAI_DB_URL = prevDbUrl;
  }
});
