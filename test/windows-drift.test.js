const test = require("node:test");
const assert = require("node:assert/strict");
const { Pointer } = require("../app/pointer");

test("Windows refuses input on physical cursor drift and yields without a corrective move", async () => {
  const moves = [];
  let released = false;
  let clicks = 0;
  const cursor = () => ({ x: -101, y: 50 });
  const pointer = new Pointer({
    cursor,
    driver: {
      cursorPixels: cursor,
      move: (p) => moves.push(p),
      unpin: () => (released = true),
    },
    delay: async () => {},
  });
  await assert.rejects(
    pointer.borrow(
      { x: -100, y: 50 },
      () => {},
      () => clicks++,
    ),
    /took control/,
  );
  assert.equal(clicks, 0);
  assert.equal(released, true);
  assert.deepEqual(moves, [{ x: -100, y: 50 }]);
});
