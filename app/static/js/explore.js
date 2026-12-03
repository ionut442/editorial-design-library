import "./save-dialog.js";
import { Gallery, observeSentinel, randomSeed } from "./gallery.js";

const galleryElement = document.querySelector("[data-gallery]");
const SEED_COOKIE = "edl_explore_seed";
const SEED_COOKIE_MAX_AGE = 60 * 60 * 24 * 365;

if (galleryElement) {
  const form = document.querySelector("[data-search-form]");
  const input = document.querySelector("[data-search-input]");
  const magazineSelect = document.querySelector("[data-filter-magazine]");
  const issueSelect = document.querySelector("[data-filter-issue]");
  const count = document.querySelector("[data-result-count]");
  const emptyNote = document.querySelector("[data-empty-note]");
  const sizeSlider = document.querySelector("[data-card-size]");
  const sizeValue = document.querySelector("[data-card-size-value]");
  const sizeSteps = document.querySelectorAll("[data-size-step]");
  const shuffleButton = document.querySelector("[data-shuffle]");
  const sentinel = document.querySelector("[data-gallery-sentinel]");

  const gallery = new Gallery(galleryElement, {
    seed: galleryElement.dataset.seed,
    query: galleryElement.dataset.query || "",
    magazine: galleryElement.dataset.magazine || "",
    issue: galleryElement.dataset.issue || "",
    pageSize: Number(galleryElement.dataset.pageSize) || 40,
    total: Number(galleryElement.dataset.total) || 0,
  });

  observeSentinel(sentinel, () => gallery.loadMore());

  function state() {
    return {
      q: input?.value.trim() || "",
      magazine: magazineSelect?.value || "",
      issue: issueSelect?.value || "",
    };
  }

  function syncUrl(next, seed) {
    const params = new URLSearchParams();
    if (next.q) params.set("q", next.q);
    if (next.magazine) params.set("magazine", next.magazine);
    if (next.issue) params.set("issue", next.issue);
    if (seed) params.set("seed", seed);
    const query = params.toString();
    history.replaceState({ ...next, seed }, "", query ? `/?${query}` : "/");
    rememberSeed(seed);
  }

  function rememberSeed(seed) {
    if (!seed) return;
    try {
      document.cookie = `${SEED_COOKIE}=${encodeURIComponent(seed)}; path=/; max-age=${SEED_COOKIE_MAX_AGE}; samesite=lax`;
    } catch (error) {
      /* ignore unavailable cookies */
    }
  }

  function updateSummary(total, query) {
    if (count) {
      count.textContent = `${total} stor${total === 1 ? "y" : "ies"}${
        query ? ` matching “${query}”` : ""
      }`;
    }
    if (emptyNote) {
      emptyNote.hidden = total !== 0;
      if (total === 0) {
        emptyNote.textContent = query
          ? "No story in this scope matches those keywords."
          : "No stories in this scope.";
      }
    }
  }

  async function apply(next, { seed = gallery.seed, updateUrl = true } = {}) {
    if (updateUrl) syncUrl(next, seed);
    try {
      const data = await gallery.reset({
        query: next.q,
        magazine: next.magazine,
        issue: next.issue,
        seed,
      });
      if (data) updateSummary(data.total, next.q);
    } catch (error) {
      if (emptyNote) {
        emptyNote.hidden = false;
        emptyNote.textContent = error.message;
      }
    }
  }

  form?.addEventListener("submit", (event) => {
    event.preventDefault();
    apply(state());
  });

  let debounce;
  input?.addEventListener("input", () => {
    window.clearTimeout(debounce);
    debounce = window.setTimeout(() => apply(state()), 300);
  });

  function filterIssues() {
    if (!issueSelect) return;
    const magazine = magazineSelect?.value || "";
    for (const option of issueSelect.querySelectorAll("option[data-magazine]")) {
      const visible = !magazine || option.dataset.magazine === magazine;
      option.hidden = !visible;
      if (option.selected && !visible) {
        option.selected = false;
        issueSelect.value = "";
      }
    }
  }

  magazineSelect?.addEventListener("change", () => {
    filterIssues();
    apply(state());
  });
  issueSelect?.addEventListener("change", () => apply(state()));

  shuffleButton?.addEventListener("click", () => {
    apply(state(), { seed: randomSeed() });
  });

  /* Put the server-chosen seed in the URL so a reload reuses it. */
  if (!new URLSearchParams(window.location.search).get("seed")) {
    syncUrl(state(), gallery.seed);
  }

  const CARD_SIZE_KEY = "edl-card-size";
  const CARD_SIZE_MIN = 100;
  const CARD_SIZE_MAX = 1500;
  const CARD_SIZE_STEP = 25;

  function clampCardSize(value) {
    const number = Math.round(Number(value) / CARD_SIZE_STEP) * CARD_SIZE_STEP;
    const clamped = Math.min(CARD_SIZE_MAX, Math.max(CARD_SIZE_MIN, number));
    return Number.isFinite(clamped) ? clamped : CARD_SIZE_MIN;
  }

  function setCardSize(value, { store = true } = {}) {
    const size = clampCardSize(value);
    /* rem, not px, so the cards grow with the interface-size control too. */
    galleryElement.style.setProperty("--card-size", `${size / 16}rem`);
    if (sizeSlider) {
      sizeSlider.value = String(size);
      sizeSlider.setAttribute("aria-valuetext", `${size} pixels`);
    }
    if (sizeValue) sizeValue.textContent = `${size} px`;
    if (!store) return;
    try {
      localStorage.setItem(CARD_SIZE_KEY, String(size));
    } catch (error) {
      /* ignore unavailable storage */
    }
  }

  sizeSlider?.addEventListener("input", () => setCardSize(sizeSlider.value));
  sizeSlider?.addEventListener("change", () => setCardSize(sizeSlider.value));

  for (const button of sizeSteps) {
    button.addEventListener("click", () => {
      const current = Number(sizeSlider?.value) || 275;
      setCardSize(current + Number(button.dataset.sizeStep));
    });
  }

  let storedCardSize = null;
  try {
    storedCardSize = localStorage.getItem(CARD_SIZE_KEY);
  } catch (error) {
    storedCardSize = null;
  }
  if (storedCardSize) setCardSize(storedCardSize, { store: false });

  window.addEventListener("popstate", () => {
    const params = new URLSearchParams(window.location.search);
    if (input) input.value = params.get("q") || "";
    if (magazineSelect) magazineSelect.value = params.get("magazine") || "";
    filterIssues();
    if (issueSelect) issueSelect.value = params.get("issue") || "";
    apply(state(), {
      seed: params.get("seed") || gallery.seed,
      updateUrl: false,
    });
  });

  filterIssues();
}
