const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const pkg = require("../package.json");

test("RYNDAI package and Windows installer identify the same product", () => {
  assert.equal(pkg.name, "ryndai");
  assert.equal(pkg.productName, "RYNDAI");
  assert.equal(pkg.build.appId, "app.ryndai.desktop");
  assert.match(pkg.build.nsis.artifactName, /^RYNDAI-/);
});

test("RYNDAI window titles, translations and tray labels use the product name", () => {
  for (const file of [
    "i18n.js",
    "presence.js",
    "controls/review.html",
    "setup.js",
  ]) {
    const source = fs.readFileSync(require.resolve("../app/" + file), "utf8");
    assert.ok(
      !source
        .split(/\r?\n/)
        .some(
          (line) => !line.trim().startsWith("//") && line.includes("Opensky"),
        ),
      file,
    );
  }
});
