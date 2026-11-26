import { api } from "./api.js";

export function createCard(item) {
  const card = document.createElement("article");
  card.className = "card";
  card.dataset.storyId = item.id;

  const media = document.createElement("a");
  media.className = "card-media";
  media.href = item.story_url;

  if (item.image_url) {
    const img = document.createElement("img");
    img.src = item.image_url;
    img.alt = `First spread of ${item.title}`;
    if (item.width) img.width = item.width;
    if (item.height) img.height = item.height;
    img.loading = "lazy";
    img.decoding = "async";
    media.append(img);
  } else {
    const placeholder = document.createElement("span");
    placeholder.className = "card-placeholder";
    placeholder.textContent = "No image available";
    media.append(placeholder);
  }

  const overlay = document.createElement("div");
  overlay.className = "card-overlay";

  const badge = document.createElement("span");
  badge.className = "badge";
  badge.textContent = `${item.spread_count} spread${item.spread_count === 1 ? "" : "s"}`;

  const save = document.createElement("button");
  save.type = "button";
  save.className = "button button-small button-invert";
  save.textContent = "Save";
  save.dataset.saveStory = item.id;
  save.dataset.saveTitle = item.title;

  overlay.append(badge, save);
  card.append(media, overlay);
  return card;
}

export class Gallery {
  constructor(container, options = {}) {
    this.container = container;
    this.endpoint = options.endpoint || "/api/items";
    this.seed = options.seed || "";
    this.query = options.query || "";
    this.magazine = options.magazine || "";
    this.issue = options.issue || "";
    this.pageSize = options.pageSize || 40;
    this.total = options.total || 0;
    this.offset = container.querySelectorAll(".card").length;
    this.loading = false;
    this.done = this.offset >= this.total;
    this.status = document.querySelector("[data-gallery-status]");
  }

  params() {
    const params = new URLSearchParams({
      seed: this.seed,
      limit: String(this.pageSize),
      offset: String(this.offset),
    });
    if (this.endpoint === "/api/items") {
      if (this.query) params.set("q", this.query);
      if (this.magazine) params.set("magazine", this.magazine);
      if (this.issue) params.set("issue", this.issue);
    }
    return params;
  }

  async loadMore() {
    if (this.loading || this.done) return null;
    this.loading = true;
    if (this.status) this.status.textContent = "Loading more…";
    try {
      const data = await api(`${this.endpoint}?${this.params()}`);
      for (const item of data.items) {
        this.container.append(createCard(item));
      }
      this.offset += data.items.length;
      this.total = data.total;
      this.done = !data.has_more || data.items.length === 0;
      if (this.status) this.status.textContent = "";
      return data;
    } catch (error) {
      if (this.status) this.status.textContent = error.message;
      throw error;
    } finally {
      this.loading = false;
    }
  }

  async reset({ query = "", magazine = "", issue = "", seed } = {}) {
    this.query = query;
    this.magazine = magazine;
    this.issue = issue;
    if (seed) this.seed = seed;
    this.container.replaceChildren();
    this.offset = 0;
    this.done = false;
    this.total = 0;
    return this.loadMore();
  }
}

export function observeSentinel(sentinel, callback) {
  if (!sentinel || !("IntersectionObserver" in window)) return null;
  const observer = new IntersectionObserver(
    (entries) => {
      if (entries.some((entry) => entry.isIntersecting)) callback();
    },
    { rootMargin: "700px" },
  );
  observer.observe(sentinel);
  return observer;
}

export function randomSeed() {
  const values = new Uint32Array(2);
  crypto.getRandomValues(values);
  return Array.from(values, (value) => value.toString(16)).join("");
}
