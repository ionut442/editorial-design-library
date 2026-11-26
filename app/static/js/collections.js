import "./save-dialog.js";
import { api } from "./api.js";
import { closeDialog, confirmAction, openDialog, toast } from "./ui.js";

const libraryDialog = document.querySelector("[data-collection-dialog]");
const libraryForm = document.querySelector("[data-collection-form]");

document.querySelectorAll("[data-new-collection]").forEach((button) => {
  button.addEventListener("click", () => {
    libraryForm?.reset();
    openDialog(libraryDialog);
  });
});

libraryDialog?.querySelectorAll("[data-collection-cancel]").forEach((button) => {
  button.addEventListener("click", () => closeDialog(libraryDialog));
});

libraryForm?.addEventListener("submit", async (event) => {
  event.preventDefault();
  const data = new FormData(libraryForm);
  const parent = data.get("parent_id");
  try {
    await api("/api/collections", {
      method: "POST",
      body: {
        name: data.get("name"),
        parent_id: parent ? Number(parent) : null,
      },
    });
    window.location.reload();
  } catch (error) {
    toast(error.message, "error");
  }
});

const savedList = document.querySelector("[data-saved-items]");
const collectionId = savedList ? Number(savedList.dataset.collectionId) : null;

if (collectionId) {
  const renameDialog = document.querySelector("[data-rename-dialog]");
  const renameForm = document.querySelector("[data-rename-form]");
  const subcollectionDialog = document.querySelector("[data-subcollection-dialog]");
  const subcollectionForm = document.querySelector("[data-subcollection-form]");
  const transferDialog = document.querySelector("[data-transfer-dialog]");
  const transferForm = document.querySelector("[data-transfer-form]");
  let transferItemId = null;

  document.querySelector("[data-rename-collection]")?.addEventListener("click", (event) => {
    renameForm.elements.name.value = event.currentTarget.dataset.name || "";
    openDialog(renameDialog);
  });
  renameDialog?.querySelectorAll("[data-rename-cancel]").forEach((button) => {
    button.addEventListener("click", () => closeDialog(renameDialog));
  });
  renameForm?.addEventListener("submit", async (event) => {
    event.preventDefault();
    try {
      await api(`/api/collections/${collectionId}`, {
        method: "PATCH",
        body: { name: renameForm.elements.name.value },
      });
      window.location.reload();
    } catch (error) {
      toast(error.message, "error");
    }
  });

  document.querySelector("[data-new-subcollection]")?.addEventListener("click", () => {
    subcollectionForm?.reset();
    openDialog(subcollectionDialog);
  });
  subcollectionDialog?.querySelectorAll("[data-subcollection-cancel]").forEach((button) => {
    button.addEventListener("click", () => closeDialog(subcollectionDialog));
  });
  subcollectionForm?.addEventListener("submit", async (event) => {
    event.preventDefault();
    try {
      const created = await api("/api/collections", {
        method: "POST",
        body: {
          name: subcollectionForm.elements.name.value,
          parent_id: collectionId,
        },
      });
      window.location.assign(`/collections/${created.id}`);
    } catch (error) {
      toast(error.message, "error");
    }
  });

  document.querySelector("[data-delete-collection]")?.addEventListener("click", async (event) => {
    const name = event.currentTarget.dataset.name || "this collection";
    if (!confirmAction(`Delete “${name}” and its subcollections? Saved source stories stay in the library.`)) {
      return;
    }
    try {
      await api(`/api/collections/${collectionId}?confirm=subtree`, { method: "DELETE" });
      window.location.assign("/collections");
    } catch (error) {
      toast(error.message, "error");
    }
  });

  async function reorder(items) {
    try {
      await api(`/api/collections/${collectionId}/items/reorder`, {
        method: "POST",
        body: { item_ids: items.map((item) => Number(item.dataset.itemId)) },
      });
    } catch (error) {
      toast(error.message, "error");
    }
  }

  savedList.addEventListener("click", async (event) => {
    const item = event.target.closest("[data-item-id]");
    if (!item) return;

    if (event.target.closest("[data-remove-item]")) {
      if (!confirmAction("Remove this saved item from the collection?")) return;
      try {
        await api(`/api/collections/${collectionId}/items/${item.dataset.itemId}`, {
          method: "DELETE",
        });
        item.remove();
        toast("Removed from collection");
      } catch (error) {
        toast(error.message, "error");
      }
      return;
    }

    if (event.target.closest("[data-move-up]")) {
      const previous = item.previousElementSibling;
      if (!previous) return;
      item.parentElement.insertBefore(item, previous);
      reorder(Array.from(savedList.children));
      return;
    }

    if (event.target.closest("[data-move-down]")) {
      const next = item.nextElementSibling;
      if (!next) return;
      item.parentElement.insertBefore(next, item);
      reorder(Array.from(savedList.children));
      return;
    }

    if (event.target.closest("[data-transfer-item]")) {
      transferItemId = Number(item.dataset.itemId);
      transferForm?.reset();
      openDialog(transferDialog);
    }
  });

  transferDialog?.querySelectorAll("[data-transfer-cancel]").forEach((button) => {
    button.addEventListener("click", () => closeDialog(transferDialog));
  });
  transferForm?.addEventListener("submit", async (event) => {
    event.preventDefault();
    const data = new FormData(transferForm);
    try {
      await api(`/api/collections/${collectionId}/items/transfer`, {
        method: "POST",
        body: {
          target_id: Number(data.get("target_id")),
          item_ids: [transferItemId],
          mode: data.get("mode") || "move",
        },
      });
      window.location.reload();
    } catch (error) {
      toast(error.message, "error");
    }
  });
}
