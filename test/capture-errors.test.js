const test = require("node:test");
const assert = require("node:assert/strict");
const {
  classifyCaptureError,
  CAPTURE_REASONS,
} = require("../app/capture-errors");
const { createShare } = require("../app/share");

test("capture-errors classifies all 9 distinct reasons with EN, TA, and redacted details", () => {
  for (const code of [
    "NO_SOURCE",
    "SOURCE_LOST",
    "BACKEND_FAILED",
    "FRAME_TIMEOUT",
    "ELEVATED_TARGET",
    "PROTECTED_CONTENT",
    "SCREEN_LOCKED",
    "NO_VISION_MODEL",
    "PROVIDER_REJECTED",
  ]) {
    assert.ok(CAPTURE_REASONS[code], `Missing reason ${code}`);
    assert.ok(CAPTURE_REASONS[code].en.length > 10);
    assert.ok(CAPTURE_REASONS[code].ta.length > 5);
    assert.ok(CAPTURE_REASONS[code].nextAction.length > 5);
  }

  const secretErr = Error(
    "NotReadableError: sk-proj-secret1234567890abcdef blocked",
  );
  secretErr.name = "NotReadableError";
  const classified = classifyCaptureError(secretErr, { platform: "win32" });
  assert.equal(classified.reason, "BACKEND_FAILED");
  assert.ok(!classified.details.includes("sk-proj-secret"));
});

test("createShare exposes lastError instead of swallowing exceptions silently", async () => {
  const share = createShare(async () => {
    throw Error("SOURCE_LOST: monitor unplugged");
  });
  let received;
  await share.answer((res) => {
    received = res;
  });
  assert.equal(received, null);
  assert.match(share.lastError?.message || "", /SOURCE_LOST/);
});
