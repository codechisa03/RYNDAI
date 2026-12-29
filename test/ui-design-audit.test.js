const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

function luminance(hex) {
  const clean = hex.replace("#", "");
  const [r, g, b] = [0, 2, 4].map((i) => {
    const c = parseInt(clean.slice(i, i + 2), 16) / 255;
    return c <= 0.03928 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4);
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

function contrastRatio(fg, bg) {
  const l1 = luminance(fg);
  const l2 = luminance(bg);
  const [hi, lo] = l1 >= l2 ? [l1, l2] : [l2, l1];
  return (hi + 0.05) / (lo + 0.05);
}

test("WCAG contrast ratios meet 4.5:1 for body text and 3:1 for controls", () => {
  const primaryOnDark = contrastRatio("#FFFFFF", "#101010");
  const secondaryOnDark = contrastRatio("#A1A1AA", "#101010");
  const whiteOnAccent = contrastRatio("#FFFFFF", "#4338CA");
  assert.ok(
    primaryOnDark >= 4.5,
    `Expected >=4.5, got ${primaryOnDark.toFixed(2)}`,
  );
  assert.ok(
    secondaryOnDark >= 4.5,
    `Expected >=4.5, got ${secondaryOnDark.toFixed(2)}`,
  );
  assert.ok(
    whiteOnAccent >= 3.0,
    `Expected >=3.0, got ${whiteOnAccent.toFixed(2)}`,
  );
});

test("setup.js explains why Continue is disabled before a key is pasted", () => {
  const src = fs.readFileSync(path.join(__dirname, "../app/setup.js"), "utf8");
  assert.match(src, /Paste a complete key to enable testing\./);
  assert.match(src, /Select your provider to enable testing\./);
  assert.match(src, /Choose another way/);
});

test("setup.css includes Nirmala UI for full Tamil glyph support and >=36px targets", () => {
  const css = fs.readFileSync(path.join(__dirname, "../app/setup.css"), "utf8");
  assert.match(css, /Nirmala UI/);
  assert.match(css, /min-height:\s*36px/);
});

test("design screenshots exist for 100%, 150%, and 200% in EN and TA", () => {
  const dir = path.join(__dirname, "../docs/design");
  for (const scale of ["100", "150", "200"]) {
    for (const lang of ["en", "ta"]) {
      const folder = path.join(dir, `${lang}-${scale}`);
      assert.ok(
        fs.existsSync(path.join(folder, "bar-idle.png")),
        `${lang}-${scale}/bar-idle.png`,
      );
      assert.ok(
        fs.existsSync(path.join(folder, "bar-approval.png")),
        `${lang}-${scale}/bar-approval.png`,
      );
      assert.ok(
        fs.existsSync(path.join(folder, "setup-1280-ai.png")),
        `${lang}-${scale}/setup-1280-ai.png`,
      );
      assert.ok(
        fs.existsSync(path.join(folder, "setup-1920-key.png")),
        `${lang}-${scale}/setup-1920-key.png`,
      );
    }
  }
});

test("commands.js supports paint, antivirus, and drag validation", () => {
  const { validate, local, programs } = require("../app/commands");
  assert.ok(programs.paint);
  assert.ok(programs.antivirus);
  assert.equal(local("open MS Paint")?.text, "paint");
  assert.equal(local("open paint")?.text, "paint");
  assert.equal(local("open antivirus")?.text, "antivirus");
  assert.equal(local("open windows defender")?.text, "antivirus");
  const valid = validate([
    { action: "drag", x: 100, y: 200, toX: 400, toY: 500 },
  ]);
  assert.equal(valid[0].action, "drag");
  assert.throws(() => validate([{ action: "drag", x: 100, y: 200 }]));
});
