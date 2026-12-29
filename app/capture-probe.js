class FrameError extends Error {
  constructor(code) {
    super(code);
    this.code = code;
  }
}
// Only the selected frame is held for the lifetime of the local preview.
function validateFrame(data, decode) {
  const prefix = "data:image/jpeg;base64,";
  if (
    typeof data !== "string" ||
    !data.startsWith(prefix) ||
    data.length > 16 * 1024 * 1024
  )
    throw new FrameError("INVALID_FRAME");
  const encoded = data.slice(prefix.length);
  const bytes = Buffer.from(encoded, "base64");
  if (
    bytes.length < 4 ||
    bytes.readUInt16BE() !== 0xffd8 ||
    bytes.readUInt16BE(bytes.length - 2) !== 0xffd9 ||
    bytes.toString("base64") !== encoded
  )
    throw new FrameError("INVALID_FRAME");
  const image = decode(bytes);
  if (!image || image.isEmpty()) throw new FrameError("EMPTY_FRAME");
  const { width, height } = image.getSize();
  if (
    ![width, height].every(
      (v) => Number.isSafeInteger(v) && v > 0 && v <= 16384,
    )
  )
    throw new FrameError("INVALID_FRAME_SIZE");
  return { width, height, format: "JPEG" };
}

async function captureProbe({ allowed, read, release, decode }) {
  if (!allowed()) throw new FrameError("NO_SOURCE");
  const start = performance.now();
  try {
    const preview = await read();
    if (!allowed()) throw new FrameError("CANCELLED");
    const timestamp = Date.now();
    return {
      ...validateFrame(preview, decode),
      preview,
      timestamp,
      ms: Math.round(performance.now() - start),
    };
  } finally {
    release();
  }
}
module.exports = { captureProbe, validateFrame };
