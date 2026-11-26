import "./save-dialog.js";
import { Gallery, observeSentinel, randomSeed } from "./gallery.js";

const galleryElement = document.querySelector("[data-gallery]");

if (galleryElement) {
  const form = document.querySelector("[data-search-form]");
  const input = document.querySelector("[data-search-input]");
  const magazineSelect = document.querySelector("[data-filter-magazine]");
  const issueSelect = document.querySelector("[data-filter-issue]");
  const count = document.querySelector("[data-result-count]");
  const emptyNote = document.querySelector("[data-empty-note]");
  const densityGroup = document.querySelector("[data-density-group]");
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

  function setDensity(value) {
    galleryElement.dataset.density = value;
    densityGroup?.querySelectorAll("[data-density]").forEach((button) => {
      button.setAttribute("aria-pressed", String(button.dataset.density === value));
    });
    try {
      localStorage.setItem("edl-density", value);
    } catch (error) {
      /* ignore unavailable storage */
    }
  }

  densityGroup?.addEventListener("click", (event) => {
    const button = event.target.closest("[data-density]");
    if (button) setDensity(button.dataset.density);
  });

  let storedDensity = null;
  try {
    storedDensity = localStorage.getItem("edl-density");
  } catch (error) {
    storedDensity = null;
  }
  if (storedDensity) setDensity(storedDensity);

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
