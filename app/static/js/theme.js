(function () {
  const root = document.documentElement;
  const stored = localStorage.getItem("snpro-theme");
  const prefersDark = window.matchMedia("(prefers-color-scheme: dark)").matches;
  const initial = stored || (prefersDark ? "dark" : "light");
  root.setAttribute("data-theme", initial);

  function currentTheme() { return root.getAttribute("data-theme") === "dark" ? "dark" : "light"; }

  function paintIcons(theme) {
    const cls = theme === "dark" ? "bi bi-sun" : "bi bi-moon-stars";
    document.querySelectorAll("#themeIcon, [data-theme-toggle] i").forEach(function (el) { el.className = cls; });
  }

  function applyTheme(next) {
    root.setAttribute("data-theme", next);
    try { localStorage.setItem("snpro-theme", next); } catch (e) {}
    paintIcons(next);
  }

  document.addEventListener("DOMContentLoaded", function () {
    paintIcons(initial);

    // All toggles: header #themeToggle + any [data-theme-toggle]
    document.querySelectorAll("#themeToggle, [data-theme-toggle]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        applyTheme(currentTheme() === "dark" ? "light" : "dark");
      });
    });

    // "Use system default": clear persisted choice, follow OS preference
    document.querySelectorAll("[data-theme-system]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        try { localStorage.removeItem("snpro-theme"); } catch (e) {}
        const sys = window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
        root.setAttribute("data-theme", sys);
        paintIcons(sys);
      });
    });
  });
})();
