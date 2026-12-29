const slides = [...document.querySelectorAll(".slide")];
const buttons = [...document.querySelectorAll(".pager button")];
const fill = document.getElementById("progress-fill");
const menuBtn = document.querySelector(".menu-btn");
const drawer = document.getElementById("nav-drawer");

function selectSlide(index) {
  slides.forEach((slide, i) => slide.classList.toggle("is-active", i === index));
  buttons.forEach((btn, i) => btn.classList.toggle("is-active", i === index));
  if (fill) fill.style.width = `${((index + 1) / slides.length) * 100}%`;
}

slides.forEach((slide, i) =>
  slide.addEventListener("click", () => selectSlide(i)),
);
buttons.forEach((btn, i) =>
  btn.addEventListener("click", () => selectSlide(i)),
);

if (menuBtn && drawer) {
  menuBtn.addEventListener("click", () => {
    const open = menuBtn.getAttribute("aria-expanded") === "true";
    menuBtn.setAttribute("aria-expanded", String(!open));
    drawer.hidden = open;
  });
}
