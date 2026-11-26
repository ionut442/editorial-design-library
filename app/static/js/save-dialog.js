import { api } from "./api.js";
import { closeDialog, openDialog, toast } from "./ui.js";

const dialog = document.querySelector("[data-save-dialog]");
const choices = dialog?.querySelector("[data-save-choices]");
const subject = dialog?.querySelector("[data-save-subject]");
const newName = dialog?.querySelector("[data-save-new-name]");

let current = null;
let savedByCollection = new Map();

function render(collections) {
  choices.replaceChildren();
  if (!collections.length) {
    const empty = document.createElement("p");
    empty.className = "muted";
    empty.textContent = "No collections yet. Create one below.";
    choices.append(empty);
    return;
  }

  for (const collection of collections) {
    const label = document.createElement("label");
    label.className = "save-choice";

    const input = document.createElement("input");
    input.type = "checkbox";
    input.checked = savedByCollection.has(collection.id);
    input.addEventListener("change", () => toggle(collection, input));

    const name = document.createElement("span");
    name.textContent = collection.path.join(" / ");

    const count = document.createElement("span");
    count.className = "muted small";
    count.textContent = `${collection.item_count} item${collection.item_count === 1 ? "" : "s"}`;

    label.append(input, name, count);
    choices.append(label);
  }
}

async function toggle(collection, input) {
  if (!current) return;
  input.disabled = true;
  try {
    if (input.checked) {
      const created = await api(`/api/collections/${collection.id}/items`, {
        method: "POST",
        body: { story_id: current.storyId, spread_id: current.spreadId },
      });
      savedByCollection.set(collection.id, created.item_id);
      toast("Saved");
    } else {
      const itemId = savedByCollection.get(collection.id);
      if (itemId) {
        await api(`/api/collections/${collection.id}/items/${itemId}`, {
          method: "DELETE",
        });
      }
      savedByCollection.delete(collection.id);
      toast("Removed from collection");
    }
  } catch (error) {
    input.checked = !input.checked;
    toast(error.message, "error");
  } finally {
    input.disabled = false;
  }
}

async function refresh() {
  const [list, saved] = await Promise.all([
    api("/api/collections"),
    api(
      `/api/saved?story_id=${encodeURIComponent(current.storyId)}` +
        (current.spreadId ? `&spread_id=${encodeURIComponent(current.spreadId)}` : ""),
    ),
  ]);
  savedByCollection = new Map(
    saved.items.map((item) => [item.collection_id, item.item_id]),
  );
  render(list.collections);
}

async function open({ storyId, spreadId = null, title = "" }) {
  current = { storyId, spreadId };
  if (subject) subject.textContent = title;
  if (choices) {
    choices.replaceChildren();
    const loading = document.createElement("p");
    loading.className = "muted";
    loading.textContent = "Loading collections…";
    choices.append(loading);
  }
  openDialog(dialog);
  try {
    await refresh();
  } catch (error) {
    if (choices) {
      choices.replaceChildren();
      const failure = document.createElement("p");
      failure.className = "notice notice-error";
      failure.textContent = error.message;
      choices.append(failure);
    }
  }
}

async function createAndSave() {
  if (!current || !newName) return;
  const name = newName.value.trim();
  if (!name) {
    newName.focus();
    return;
  }
  try {
    const collection = await api("/api/collections", {
      method: "POST",
      body: { name },
    });
    await api(`/api/collections/${collection.id}/items`, {
      method: "POST",
      body: { story_id: current.storyId, spread_id: current.spreadId },
    });
    newName.value = "";
    toast(`Saved to “${collection.name}”`);
    await refresh();
  } catch (error) {
    toast(error.message, "error");
  }
}

if (dialog) {
  dialog.querySelectorAll("[data-save-close]").forEach((button) => {
    button.addEventListener("click", () => closeDialog(dialog));
  });
  dialog.addEventListener("click", (event) => {
    if (event.target === dialog) closeDialog(dialog);
  });
  dialog.querySelector("[data-save-new]")?.addEventListener("click", createAndSave);
  newName?.addEventListener("keydown", (event) => {
    if (event.key === "Enter") {
      event.preventDefault();
      createAndSave();
    }
  });

  document.addEventListener("click", (event) => {
    const storyButton = event.target.closest("[data-save-story]");
    if (storyButton) {
      event.preventDefault();
      open({
        storyId: storyButton.dataset.saveStory,
        title: storyButton.dataset.saveTitle || "",
      });
      return;
    }
    const spreadButton = event.target.closest("[data-save-spread]");
    if (spreadButton) {
      event.preventDefault();
      const [storyId, spreadId] = spreadButton.dataset.saveSpread.split(":");
      open({
        storyId,
        spreadId,
        title: spreadButton.dataset.saveTitle || "",
      });
    }
  });
}
