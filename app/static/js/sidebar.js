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
  function focusFirstInDrawer() {
    var sidebar = shell.querySelector('.sidebar');
    if (!sidebar) return;
    var focusable = sidebar.querySelectorAll('a[href], button:not([disabled]), input:not([disabled]), [tabindex]:not([tabindex="-1"])');
    for (var i = 0; i < focusable.length; i++) {
      if (focusable[i].offsetParent !== null) { focusable[i].focus(); return; }
    }
  }

  function openDrawer() {
    shell.classList.add("drawer-open");
    if (backdrop) backdrop.hidden = false;
    if (toggle) toggle.setAttribute("aria-expanded", "true");
    document.body.classList.add("drawer-open-body");
    // Move keyboard focus into the drawer for mobile keyboard/screen-reader users.
    focusFirstInDrawer();
  }
  function closeDrawer() {
    var wasOpen = shell.classList.contains("drawer-open");
    shell.classList.remove("drawer-open");
    if (backdrop) backdrop.hidden = true;
    if (toggle) toggle.setAttribute("aria-expanded", "false");
    document.body.classList.remove("drawer-open-body");
    // Return focus to the toggle when closing an open mobile drawer.
    if (wasOpen && toggle && isMobile()) {
      try { toggle.focus(); } catch (e) {}
    }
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
    if (e.key === "Escape" && shell.classList.contains("drawer-open")) {
      closeDrawer();
    }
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
  // Compare pathname AND anchor hash. Previously the hash was stripped before
  // comparing, so on the guest landing page "/" both "Home" (href "/") and
  // "All Tools" (href "/#all-tools") normalized to "/" and BOTH received
  // aria-current="page" -> two active sidebar items on the home route.
  function markCurrent() {
    var herePath = window.location.pathname.replace(/\/+$/, "") || "/";
    var hereHash = (window.location.hash || "").replace(/^#/, "");
    document.querySelectorAll(".sidebar-link").forEach(function (a) {
      var href = a.getAttribute("href") || "";
      var hashIndex = href.indexOf("#");
      var linkPath = (hashIndex >= 0 ? href.slice(0, hashIndex) : href).split("?")[0].replace(/\/+$/, "") || "/";
      var linkHash = hashIndex >= 0 ? href.slice(hashIndex + 1) : "";
      if (linkPath === herePath && linkHash === hereHash) {
        a.setAttribute("aria-current", "page");
      } else {
        a.removeAttribute("aria-current");
      }
    });
  }
  markCurrent();
  // In-page anchors ("All Tools" -> #all-tools) don't reload the document,
  // so re-evaluate when the hash changes.
  window.addEventListener("hashchange", markCurrent);
})();
