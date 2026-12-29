const inside = (value, max) => Math.max(8, Math.min(value, max - 8));
function bubble(text) {
  const label = document.createElement("span");
  label.dir = "auto";
  label.textContent = text;
  return label;
}
// Ryndai northwest arrow cursor with hotspot at top-left tip (0,0).
function pointer() {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 18 22");
  svg.setAttribute("aria-hidden", "true");
  svg.innerHTML =
    '<path d="M2 2L7.2 19.5C7.6 20.8 9.4 20.9 9.9 19.6L12.1 13.8L17.4 11.4C18.6 10.8 18.5 9.1 17.2 8.6L2 2Z"/>';
  return svg;
}
function cursorTag() {
  const tag = document.createElement("span");
  tag.className = "cursor-tag";
  tag.textContent = "Ryndai";
  return tag;
}
function placeLabel(
  el,
  step,
  x = (step.x * innerWidth) / 1000,
  y = (step.y * innerHeight) / 1000,
  below = y < innerHeight / 2,
) {
  const label = bubble(step.text);
  const tag = cursorTag();
  el.replaceChildren(label, pointer(), tag);
  const w = label.offsetWidth;
  const h = label.offsetHeight;
  const offset = 30 + tag.offsetHeight;
  tag.style.left =
    inside(x - tag.offsetWidth / 2, innerWidth - tag.offsetWidth) - x + "px";
  tag.style.top = (below ? 22 : -22 - tag.offsetHeight) + "px";
  el.classList.toggle("below", below);
  label.style.left = inside(x - w / 2, innerWidth - w) - x + "px";
  label.style.top =
    inside(below ? y + offset : y - offset - h, innerHeight - h) - y + "px";
}
// Under a box or a line, or above it near the bottom of the screen.
function placeCaption(el, text) {
  const label = bubble(text);
  el.append(label);
  // Layout sizes, not what's on screen. The mark is still growing into place.
  const { offsetLeft: x, offsetTop: y, offsetWidth, offsetHeight } = el;
  const w = label.offsetWidth;
  const h = label.offsetHeight;
  const gap = 12;
  const under = y + offsetHeight + gap;
  const top = under + h <= innerHeight - 8 ? under : y - gap - h;
  const left = x + (offsetWidth - w) / 2;
  label.style.left = inside(left, innerWidth - w) - x - el.clientLeft + "px";
  label.style.top = inside(top, innerHeight - h) - y - el.clientTop + "px";
}

function renderMultiCursors(container, strokes) {
  if (!container || !Array.isArray(strokes)) return;
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("width", String(innerWidth));
  svg.setAttribute("height", String(innerHeight));
  svg.style.cssText =
    "position:fixed;inset:0;pointer-events:none;z-index:9998;";
  container.append(svg);

  for (const stroke of strokes) {
    if (!Array.isArray(stroke.points) || stroke.points.length === 0) continue;
    const poly = document.createElementNS(
      "http://www.w3.org/2000/svg",
      "polyline",
    );
    poly.setAttribute("fill", "none");
    poly.setAttribute("stroke", stroke.color || "#38BDF8");
    poly.setAttribute("stroke-width", "3");
    poly.setAttribute("stroke-linecap", "round");
    poly.setAttribute("stroke-linejoin", "round");
    svg.append(poly);

    const cursorEl = document.createElement("div");
    cursorEl.className = "mark pointer";
    cursorEl.append(pointer(), cursorTag());
    container.append(cursorEl);

    let idx = 0;
    const acc = [];
    const timer = setInterval(() => {
      if (idx >= stroke.points.length) {
        clearInterval(timer);
        return;
      }
      const [px, py] = stroke.points[idx++];
      acc.push(`${px},${py}`);
      poly.setAttribute("points", acc.join(" "));
      cursorEl.style.transform = `translate(${px}px, ${py}px)`;
    }, 60);
  }
}
