const test = require("node:test");
const assert = require("node:assert/strict");
const { validateFrame, captureProbe } = require("../app/capture-probe");
test("capture validation rejects corrupt, oversized and empty frames before presentation", () => {
  const decode = () => ({ isEmpty: () => true });
  for (const input of [
    null,
    "",
    "data:,",
    "data:image/jpeg;base64,!",
    "data:image/png;base64,AAAA",
  ]) {
    assert.throws(() => validateFrame(input, decode), /FRAME/);
  }
});
test("a revoked grant discards a late image and releases the stream", async () => {
  let released = 0;
  let permitted = true;
  await assert.rejects(
    captureProbe({
      allowed: () => permitted,
      read: async () => {
        permitted = false;
        return "sensitive";
      },
      release: () => released++,
      decode: () => assert.fail("must not decode revoked frame"),
    }),
    /CANCELLED/,
  );
  assert.equal(released, 1);
});
