// Corner shapes follow the system, as in RYNDAI's other windows.
if (!/Mac/.test(navigator.platform))
  document.documentElement.classList.add("win");
if (navigator.platform.startsWith("Win"))
  document.documentElement.classList.add("windows");
// The full-screen window can be a fraction of a DIP wider than the monitor.
// Position its marks from the native pixel offset when supplied.
function overlayPoint({ x, y }, pixel) {
  if (pixel)
    return { x: pixel.x / devicePixelRatio, y: pixel.y / devicePixelRatio };
  return { x: (x * innerWidth) / 1000, y: (y * innerHeight) / 1000 };
}
const place = (el, left, top, width, height) =>
  Object.assign(el.style, {
    left: left + "px",
    top: top + "px",
    width: width + "px",
    height: height + "px",
  });
function add(action) {
  const el = document.createElement("div");
  el.className = "mark " + action;
  document.body.append(el);
  return el;
}
// A box stands a little outside its target, but never off the screen.
function drawBox(el, x, y, w, h) {
  const edge = 4;
  const left = Math.max(edge, x - 10);
  const top = Math.max(edge, y - 10);
  const right = Math.min(innerWidth - edge, x + w + 10);
  const bottom = Math.min(innerHeight - edge, y + h + 10);
  place(el, left, top, Math.max(0, right - left), Math.max(0, bottom - top));
}
function drawLine(el, x, y, w, h) {
  place(el, x, y, w, h);
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("width", "100%");
  svg.setAttribute("height", "100%");
  svg.innerHTML = '<line x2="100%" y2="100%"/>';
  el.append(svg);
}
// Ryndai's overlay pointer. The tip is the exact place. It
// glides there from where it last was, and dips as it presses.
let peak;
function movePointer(step, pixel) {
  const { x, y } = overlayPoint(step, pixel);
  const at = `translate(${x}px, ${y}px)`;
  if (!peak?.isConnected) {
    peak = document.createElement("div");
    peak.replaceChildren(pointer(), cursorTag());
    peak.className = "pointer";
    document.body.append(peak);
    // The first time, it comes up from a little below.
    peak.style.transform = at + " translate(40px, 60px)";
    void peak.offsetWidth;
  }
  peak.className = step.slow ? "pointer slow" : "pointer";
  peak.style.transform = at;
}
function tapPointer() {
  if (!peak) return;
  peak.classList.remove("tap");
  void peak.offsetWidth;
  peak.classList.add("tap");
}
function drawGuide(s, pixel) {
  const { x, y } = overlayPoint(s, pixel);
  const w = s.w != null ? (s.w * innerWidth) / 1000 : 0;
  const h = s.h != null ? (s.h * innerHeight) / 1000 : 0;
  if (w > 0 && h > 0) {
    const ring = add("target-ring");
    if (s.id) ring.dataset.id = s.id;
    drawBox(ring, x, y, w, h);
  }
  // Anchor the 22px indigo arrow tip to the control edge.
  const tipX = w > 0 ? x + w / 2 : x;
  const tipY = h > 0 ? y + h : y;
  const g = add("guide-pointer");
  if (s.id) g.dataset.id = s.id;
  place(g, tipX, tipY, 0, 0);
  g.innerHTML =
    '<svg viewBox="0 0 22 22"><path d="M2 2 L19 9 L11 12 L8 19 Z"/></svg>';
  const badge = document.createElement("span");
  badge.className = "guide-badge";
  badge.textContent = "Ryndai";
  badge.style.left = "18px";
  badge.style.top = "14px";
  g.append(badge);
  if (s.text) {
    const hint = document.createElement("span");
    hint.className = "guide-hint";
    hint.textContent = s.text;
    // Place hint on the side with most space, never covering the target.
    const spaceBelow = innerHeight - (y + h);
    const spaceAbove = y;
    const placeBelow = spaceBelow >= spaceAbove || spaceAbove < 64;
    hint.style.left = tipX + 260 > innerWidth ? "-220px" : "18px";
    hint.style.top = placeBelow ? "38px" : -(h + 44) + "px";
    g.append(hint);
  }
}
sky.on("clear", () => document.body.replaceChildren());
sky.on("dismiss", (id) => {
  if (!id) return;
  for (const el of document.querySelectorAll(`[data-id="${id}"]`)) el.remove();
});
sky.on("mark", (s, pixel) => {
  if (s.action === "pointer") return movePointer(s, pixel);
  if (s.action === "tap") return tapPointer();
  if (s.action === "guide") return drawGuide(s, pixel);
  if (s.action === "ripple") {
    const r = add("click-ripple");
    const { x, y } = overlayPoint(s, pixel);
    place(r, x, y, 24, 24);
    setTimeout(() => r.remove(), 400);
    return;
  }
  if (s.action === "numbers") {
    document.body.replaceChildren();
    for (const [i, { x, y }] of s.points.entries()) {
      const badge = add("number");
      badge.style.left = x + "px";
      badge.style.top = y + "px";
      badge.textContent = String(i + 1);
    }
    return;
  }
  const { x, y } = overlayPoint(s, pixel);
  if (s.action === "label" && pixel && s.targetSize) {
    const { width, height } = s.targetSize;
    if (![width, height].every((n) => Number.isFinite(n) && n > 0)) return;
    // UI Automation checks the floored center in native pixels. Undo the
    // rounding before converting the two edges to logical coordinates.
    const left = (pixel.x - Math.floor(width / 2)) / devicePixelRatio;
    const top = (pixel.y - Math.floor(height / 2)) / devicePixelRatio;
    const bottom =
      (pixel.y - Math.floor(height / 2) + height) / devicePixelRatio;
    if (
      left < 0 ||
      top < 0 ||
      left + width / devicePixelRatio > innerWidth ||
      bottom > innerHeight
    )
      return;
    const ring = add("target-ring");
    drawBox(ring, left, top, width / devicePixelRatio, bottom - top);
    const below = innerHeight - bottom >= top;
    const tip = below ? bottom : top;
    const label = add("label");
    place(label, x, tip, 0, 0);
    return placeLabel(label, s, x, tip, below);
  }
  const el = add(s.action);
  if (s.id) el.dataset.id = s.id;
  if (s.action === "label") {
    place(el, x, y, 0, 0);
    return placeLabel(el, s, x, y);
  }
  const w = ((s.w || 0) * innerWidth) / 1000;
  const h = ((s.h || 0) * innerHeight) / 1000;
  if (s.action === "line") drawLine(el, x, y, w, h);
  else if (s.action === "underline") place(el, x, y + h, w, 3);
  else drawBox(el, x, y, w, h);
  if (s.text) placeCaption(el, s.text);
});
