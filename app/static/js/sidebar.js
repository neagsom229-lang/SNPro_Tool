/* SNPro sidebar: collapsible desktop + responsive mobile drawer. No inline styles. */
(function () {
  var root = document.documentElement;
  var shell = document.querySelector(".app-shell");
  var toggle = document.getElementById("sidebarToggle");
  var closeBtn = document.getElementById("sidebarClose");
  var backdrop = document.getElementById("sidebarBackdrop");
  var STORAGE_KEY = "snpro-sidebar-collapsed";

  if (!shell) return;

  /* ---- Desktop collapse (persisted, restrained) ---- */
  var mqDesktop = window.matchMedia("(min-width: 992px)");

  function applyCollapsed(collapsed) {
    shell.classList.toggle("sidebar-collapsed", collapsed);
    try { localStorage.setItem(STORAGE_KEY, collapsed ? "1" : "0"); } catch (e) {}
  }

  // restore preference on desktop
  if (mqDesktop.matches) {
    try { applyCollapsed(localStorage.getItem(STORAGE_KEY) === "1"); } catch (e) {}
  }

  /* ---- Mobile drawer ---- */
  function openDrawer() {
    shell.classList.add("drawer-open");
    if (backdrop) backdrop.hidden = false;
    if (toggle) toggle.setAttribute("aria-expanded", "true");
    document.body.classList.add("drawer-open-body");
  }
  function closeDrawer() {
    shell.classList.remove("drawer-open");
    if (backdrop) backdrop.hidden = true;
    if (toggle) toggle.setAttribute("aria-expanded", "false");
    document.body.classList.remove("drawer-open-body");
  }

  function isMobile() { return !mqDesktop.matches; }

  if (toggle) {
    toggle.addEventListener("click", function () {
      if (isMobile()) {
        shell.classList.contains("drawer-open") ? closeDrawer() : openDrawer();
      } else {
        applyCollapsed(!shell.classList.contains("sidebar-collapsed"));
        toggle.setAttribute("aria-expanded", shell.classList.contains("sidebar-collapsed") ? "false" : "true");
      }
    });
  }
  if (closeBtn) closeBtn.addEventListener("click", closeDrawer);
  if (backdrop) backdrop.addEventListener("click", closeDrawer);

  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape") closeDrawer();
  });

  // close drawer after navigation on mobile
  document.querySelectorAll(".sidebar-link, .sidebar-footer a").forEach(function (a) {
    a.addEventListener("click", function () { if (isMobile()) closeDrawer(); });
  });

  // reset state when crossing breakpoint
  mqDesktop.addEventListener("change", function (e) {
    closeDrawer();
    if (e.matches) {
      try { applyCollapsed(localStorage.getItem(STORAGE_KEY) === "1"); } catch (err) {}
    } else {
      shell.classList.remove("sidebar-collapsed");
    }
  });

  // mark current page (progressive enhancement)
  var here = window.location.pathname.replace(/\/+$/, "") || "/";
  document.querySelectorAll(".sidebar-link").forEach(function (a) {
    var href = (a.getAttribute("href") || "").split("#")[0].split("?")[0].replace(/\/+$/, "") || "/";
    if (href === here) a.setAttribute("aria-current", "page");
  });
})();
