const test = require("node:test");
const assert = require("node:assert/strict");
const { existsSync, readFileSync } = require("node:fs");
const { join } = require("node:path");
const { version } = require("../package.json");

const docs = join(__dirname, "../docs");
const page = readFileSync(join(docs, "index.html"), "utf8");
const links = [...page.matchAll(/\s(?:href|src|poster)="([^"]+)"/g)].map(
  (match) => match[1],
);

test("every link inside the website leads somewhere", () => {
  const ids = new Set(
    [...page.matchAll(/\sid="([^"]+)"/g)].map((match) => match[1]),
  );
  for (const link of links) {
    if (/^https:/.test(link)) continue;
    const [file, hash] = link.split("#");
    if (file) {
      const dir = /^(demo|screenshots|wallpapers)\//.exec(file)?.[1];
      if (dir && !existsSync(join(docs, dir))) continue;
      assert.ok(existsSync(join(docs, file)), link);
    } else assert.ok(ids.has(hash), link);
  }
  // Navigation and promotional sections exist on the page.
  for (const id of ["install", "setup", "usage", "settings", "questions"])
    assert.ok(ids.has(id), id);
});

test("the website offers the current version for each system", () => {
  const downloads = links.filter((link) => link.includes("/download/"));
  const expected = `https://github.com/codechisa03/RYNDAI/releases/download/v${version}/RYNDAI-${version}-win-x64-Setup.exe`;
  assert.ok(downloads.length >= 1);
  for (const link of downloads) assert.equal(link, expected);
  assert.match(page, new RegExp(`Version ${version.replaceAll(".", "\\.")},`));
});

test("the website loads nothing from other servers", () => {
  const loaded = [
    ...page.matchAll(
      /<(?:script|img|source|track|link rel="stylesheet")[^>]*\s(?:src|href)="([^"]+)"/g,
    ),
  ].map((match) => match[1]);
  assert.ok(loaded.length > 5);
  for (const file of loaded) assert.doesNotMatch(file, /^(?:https?:)?\/\//);
  for (const file of ["site.css", "site.js"])
    assert.doesNotMatch(
      readFileSync(join(docs, file), "utf8"),
      /https?:|fetch\(|XMLHttpRequest|sendBeacon/,
    );
});
