const test = require("node:test");
const assert = require("node:assert/strict");
const { setOption, screenAllowed } = require("../app/options");
const { language, translate } = require("../app/i18n");

test("screen permission is explicit on Windows and cannot be granted by a string", () => {
  assert.equal(screenAllowed({}, "win32"), false);
  assert.equal(screenAllowed({ onboarded: true }, "win32"), false);
  assert.throws(() => setOption({}, "screenSharing", "true"));
  const yes = setOption({ voice: false }, "screenSharing", true);
  assert.equal(screenAllowed(yes, "win32"), true);
  const no = setOption(yes, "screenSharing", false);
  assert.equal(screenAllowed(no, "win32"), false);
  assert.equal(no.voice, false);
  assert.equal(screenAllowed({}, "darwin"), true);
});

test("Tamil setup announces the recipient without altering its name", () => {
  assert.equal(language("ta-IN"), "ta");
  assert.equal(
    translate("ta", "Continue with {service}", { service: "OpenRouter" }),
    "OpenRouter உடன் தொடரவும்",
  );
});
