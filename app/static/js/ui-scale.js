/* Interface size. --ui-scale multiplies the root font size, so every rem-based
   size (type, padding, controls, tags, gallery cards) grows together; the
   responsive breakpoints keep working because they are viewport-based. */

const MIN = 1;
const MAX = 2.5;
const STEP = 0.25;
const KEY = "edl-ui-scale";

const readout = document.querySelector("[data-ui-zoom-value]");
const steps = document.querySelectorAll("[data-ui-zoom]");

let scale = 1;

function clamp(value) {
  const rounded = Math.round(value / STEP) * STEP;
  return Number(Math.min(MAX, Math.max(MIN, rounded)).toFixed(2));
}

function syncButtons() {
  for (const button of steps) {
    const direction = Number(button.dataset.uiZoom);
    button.disabled = direction > 0 ? scale >= MAX : scale <= MIN;
  }
}

function apply(next, { store = true } = {}) {
  scale = clamp(next);
  document.documentElement.style.setProperty("--ui-scale", String(scale));
  if (readout) readout.textContent = `${Math.round(scale * 100)}%`;
  syncButtons();
  if (!store) return;
  try {
    localStorage.setItem(KEY, String(scale));
  } catch (error) {
    /* storage may be unavailable; the size still applies for this page */
  }
}

for (const button of steps) {
  button.addEventListener("click", () => {
    apply(scale + Number(button.dataset.uiZoom) * STEP);
  });
}

let stored = null;
try {
  stored = Number(localStorage.getItem(KEY));
} catch (error) {
  stored = null;
}
apply(stored || MIN, { store: false });
