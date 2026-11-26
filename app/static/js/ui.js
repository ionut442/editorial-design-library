export function toast(message, tone = "info") {
  const stack = document.querySelector("[data-toasts]");
  if (!stack) return;
  const item = document.createElement("p");
  item.className = `toast${tone === "error" ? " toast-error" : ""}`;
  item.textContent = message;
  stack.append(item);
  window.setTimeout(() => item.remove(), 4500);
}

export function openDialog(dialog) {
  if (dialog && !dialog.open) dialog.showModal();
}

export function closeDialog(dialog) {
  if (dialog && dialog.open) dialog.close();
}

export function confirmAction(message) {
  return window.confirm(message);
}

export function escapeText(value) {
  return String(value ?? "");
}
