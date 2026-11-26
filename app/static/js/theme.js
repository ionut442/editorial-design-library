const button = document.querySelector("[data-theme-toggle]");

function apply(theme) {
  document.documentElement.dataset.theme = theme;
  try {
    localStorage.setItem("edl-theme", theme);
  } catch (error) {
    /* storage may be unavailable; the theme still applies for this page */
  }
}

button?.addEventListener("click", () => {
  const next =
    document.documentElement.dataset.theme === "dark" ? "light" : "dark";
  apply(next);
});

if (window.matchMedia) {
  window
    .matchMedia("(prefers-color-scheme: dark)")
    .addEventListener("change", (event) => {
      let stored = null;
      try {
        stored = localStorage.getItem("edl-theme");
      } catch (error) {
        stored = null;
      }
      if (!stored) {
        document.documentElement.dataset.theme = event.matches ? "dark" : "light";
      }
    });
}
