import "./save-dialog.js";
import { Gallery, observeSentinel } from "./gallery.js";

const spreads = Array.from(document.querySelectorAll("[data-spread-index]"));
const viewer = document.querySelector("[data-viewer]");
const viewerImage = viewer?.querySelector("[data-viewer-image]");
const viewerCaption = viewer?.querySelector("[data-viewer-caption]");

let index = 0;
let zoom = 1;

function setZoom(value) {
  zoom = Math.min(4, Math.max(1, value));
  if (viewerImage) viewerImage.style.transform = `scale(${zoom})`;
}

function show(nextIndex) {
  if (!spreads.length || !viewerImage) return;
  index = (nextIndex + spreads.length) % spreads.length;
  const figure = spreads[index];
  viewerImage.src = figure.dataset.src;
  viewerImage.alt = figure.dataset.caption || "Spread";
  if (viewerCaption) viewerCaption.textContent = figure.dataset.caption || "";
  setZoom(1);
}

document.addEventListener("click", (event) => {
  const opener = event.target.closest("[data-open-viewer]");
  if (!opener) return;
  const figure = opener.closest("[data-spread-index]");
  if (!figure || !viewer) return;
  show(Number(figure.dataset.spreadIndex) || 0);
  viewer.showModal();
});

viewer?.addEventListener("close", () => setZoom(1));
viewer?.querySelector("[data-viewer-close]")?.addEventListener("click", () => viewer.close());
viewer?.querySelector("[data-viewer-prev]")?.addEventListener("click", () => show(index - 1));
viewer?.querySelector("[data-viewer-next]")?.addEventListener("click", () => show(index + 1));
viewer?.querySelector("[data-viewer-zoom-in]")?.addEventListener("click", () => setZoom(zoom + 0.5));
viewer?.querySelector("[data-viewer-zoom-out]")?.addEventListener("click", () => setZoom(zoom - 0.5));

viewer?.addEventListener("click", (event) => {
  if (event.target === viewer) viewer.close();
});

document.addEventListener("keydown", (event) => {
  if (!viewer?.open) return;
  if (event.key === "ArrowRight") {
    event.preventDefault();
    show(index + 1);
  } else if (event.key === "ArrowLeft") {
    event.preventDefault();
    show(index - 1);
  } else if (event.key === "Escape") {
    event.preventDefault();
    viewer.close();
  } else if (event.key === "+" || event.key === "=") {
    event.preventDefault();
    setZoom(zoom + 0.5);
  } else if (event.key === "-") {
    event.preventDefault();
    setZoom(zoom - 0.5);
  }
});

const similarElement = document.querySelector("[data-gallery][data-endpoint]");
if (similarElement) {
  const gallery = new Gallery(similarElement, {
    endpoint: similarElement.dataset.endpoint,
    seed: similarElement.dataset.seed,
    pageSize: Number(similarElement.dataset.pageSize) || 12,
    total: Number(similarElement.dataset.total) || 0,
  });
  observeSentinel(
    document.querySelector("[data-gallery-sentinel]"),
    () => gallery.loadMore(),
  );
}
