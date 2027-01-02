/* SNPro marketing pages: nav drawer, tool filter/search, workflow preview,
   before/after slider. Progressive enhancement only - every section stays
   readable and navigable with JavaScript disabled. */
(function () {
  "use strict";

  function prefersReducedMotion() {
    return window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  }

  /* ------------------------------------------------ mobile nav drawer */
  var nav = document.querySelector("[data-mkt-nav]");
  var navToggle = document.querySelector("[data-nav-toggle]");
  var navIcon = document.querySelector("[data-nav-icon]");

  function closeNav() {
    if (!nav || !navToggle) return;
    nav.classList.remove("is-open");
    navToggle.setAttribute("aria-expanded", "false");
    navToggle.setAttribute("aria-label", "Open menu");
    if (navIcon) navIcon.className = "bi bi-list";
  }

  if (nav && navToggle) {
    navToggle.addEventListener("click", function () {
      var open = nav.classList.toggle("is-open");
      navToggle.setAttribute("aria-expanded", String(open));
      navToggle.setAttribute("aria-label", open ? "Close menu" : "Open menu");
      if (navIcon) navIcon.className = open ? "bi bi-x-lg" : "bi bi-list";
    });
    nav.querySelectorAll(".mkt-links a").forEach(function (a) {
      a.addEventListener("click", closeNav);
    });
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape") closeNav();
    });
    document.addEventListener("click", function (e) {
      if (!nav.contains(e.target)) closeNav();
    });
  }

  /* --------------------------------------- tool category filter + search */
  var chips = Array.prototype.slice.call(document.querySelectorAll("[data-filter]"));
  var cards = Array.prototype.slice.call(document.querySelectorAll(".tool-card"));
  var groups = Array.prototype.slice.call(document.querySelectorAll("[data-group]"));
  var searchInput = document.querySelector("[data-tool-search]");
  var status = document.querySelector("[data-filter-status]");
  var empty = document.querySelector("[data-filter-empty]");
  var reset = document.querySelector("[data-filter-reset]");
  var state = { cat: "all", q: "" };

  function applyFilters() {
    var visible = 0;
    cards.forEach(function (card) {
      var catOk = state.cat === "all" || card.getAttribute("data-category") === state.cat;
      var haystack = card.getAttribute("data-search") || "";
      var qOk = !state.q || haystack.indexOf(state.q) !== -1;
      var show = catOk && qOk;
      card.hidden = !show;
      if (show) visible += 1;
    });
    groups.forEach(function (group) {
      group.hidden = !group.querySelector(".tool-card:not([hidden])");
    });
    chips.forEach(function (chip) {
      var active = chip.getAttribute("data-filter") === state.cat;
      chip.classList.toggle("is-active", active);
      chip.setAttribute("aria-pressed", String(active));
    });
    if (status) {
      var scope = state.cat === "all" ? "all" : state.cat;
      status.textContent = state.q
        ? 'Showing ' + visible + " of " + cards.length + " tools for \u201c" + state.q + "\u201d."
        : "Showing " + visible + " " + scope + " tools.";
    }
    if (empty) empty.hidden = visible !== 0;
  }

  chips.forEach(function (chip) {
    chip.addEventListener("click", function () {
      state.cat = chip.getAttribute("data-filter");
      applyFilters();
    });
  });
  if (searchInput) {
    searchInput.addEventListener("input", function () {
      state.q = searchInput.value.trim().toLowerCase();
      applyFilters();
    });
  }
  if (reset) {
    reset.addEventListener("click", function () {
      state.cat = "all";
      state.q = "";
      if (searchInput) searchInput.value = "";
      applyFilters();
      if (searchInput) searchInput.focus();
    });
  }

  /* ------------------------------------------------ workflow preview lab */
  var wf = document.querySelector("[data-workflow]");
  if (wf) {
    var tabs = Array.prototype.slice.call(wf.querySelectorAll("[data-wf-template]"));
    var screen = wf.querySelector("[data-wf-screen]");
    var caption = wf.querySelector("[data-wf-caption]");
    var hud = wf.querySelector("[data-wf-hud]");
    var mini = wf.querySelector("[data-wf-mini]");
    var progress = wf.querySelector("[data-wf-progress]");
    var fill = wf.querySelector("[data-wf-fill]");
    var statusEl = wf.querySelector("[data-wf-status]");
    var runBtn = wf.querySelector("[data-wf-run]");
    var steps = Array.prototype.slice.call(wf.querySelectorAll("[data-wf-step]"));
    var out = {};
    wf.querySelectorAll("[data-wf-out]").forEach(function (el) {
      out[el.getAttribute("data-wf-out")] = el;
    });
    var timer = null;
    var running = false;
    var activeTab = tabs[0] || null;
    var STEP_MS = prefersReducedMotion() ? 90 : 420;

    var CAPTIONS = [
      "Analyzing clips…",
      "Cutting + crossfading…",
      "Captioning speech…",
      "Grading + ducking music…",
      "Exporting MP4…"
    ];

    function setText(key, value) {
      if (out[key]) out[key].textContent = value;
    }

    function selectTab(tab, moveFocus) {
      if (!tab) return;
      activeTab = tab;
      tabs.forEach(function (t) {
        var on = t === tab;
        t.classList.toggle("is-active", on);
        t.setAttribute("aria-selected", String(on));
        t.tabIndex = on ? 0 : -1;
      });
      var d = tab.dataset;
      if (screen) {
        screen.setAttribute("data-aspect", d.aspect || "16:9");
        screen.setAttribute("data-caption-position", d.captionPosition || "bottom");
        screen.style.setProperty("--wf-contrast", d.contrast || 1);
        screen.style.setProperty("--wf-saturation", d.saturation || 1);
        screen.style.setProperty("--wf-brightness", d.brightness || 0);
        screen.style.setProperty("--wf-caption-size", (d.captionSize || 48) + "px");
      }
      setText("aspect", d.aspect || "16:9");
      setText("resolution", d.resolution || "auto");
      setText("transition", (d.transition || "none") + " " + (d.duration || 0) + "s");
      setText("ducking", d.ducking || "0");
      setText("grade", "C " + (d.contrast || 1) + " · S " + (d.saturation || 1));
      setText("caption", (d.captionSize || 48) + " px · " + (d.captionPosition || "bottom"));
      if (hud) hud.textContent = (d.resolution || "auto") + " · " + (d.transition || "none") + " " + (d.duration || 0) + "s";
      resetPreview();
      if (moveFocus) tab.focus();
    }

    function setRunState(state) {
      running = state === "running";
      if (!runBtn) return;
      if (running) {
        runBtn.innerHTML = '<i class="bi bi-stop-fill" aria-hidden="true"></i> Stop';
        runBtn.setAttribute("aria-label", "Stop the preview");
      } else {
        runBtn.innerHTML = '<i class="bi bi-play-fill" aria-hidden="true"></i> Run preview';
        runBtn.setAttribute("aria-label", "Run the workflow preview");
      }
    }

    function stopPreview(message) {
      if (timer) {
        clearTimeout(timer);
        timer = null;
      }
      setRunState("idle");
      steps.forEach(function (step) { step.classList.remove("is-active", "is-done"); });
      if (progress) progress.setAttribute("aria-valuenow", "0");
      if (fill) fill.style.width = "0%";
      if (mini) mini.style.width = "0%";
      if (statusEl) statusEl.textContent = message || ((window.SNPRO_I18N||{}).stopped||"Stopped");
      if (screen) screen.classList.remove("is-playing");
    }

    function resetPreview() {
      stopPreview("Ready");
      if (caption) caption.textContent = (window.SNPRO_I18N||{}).everyFrameGraded||"Every frame, graded.";
    }

    function runPreview() {
      // The button doubles as Stop while running, so the preview can never
      // feel stuck: every state is interruptible and leaves a clean UI.
      if (running) {
        stopPreview("Stopped");
        return;
      }
      resetPreview();
      setRunState("running");
      if (screen && !prefersReducedMotion()) screen.classList.add("is-playing");
      var i = 0;

      function tick() {
        timer = null;
        if (!running) return;
        if (i > 0) {
          steps[i - 1].classList.remove("is-active");
          steps[i - 1].classList.add("is-done");
        }
        if (i < steps.length) {
          steps[i].classList.add("is-active");
          if (caption) caption.textContent = CAPTIONS[i];
          if (statusEl) statusEl.textContent = "Step " + (i + 1) + " of " + steps.length + " - " + CAPTIONS[i].replace("…", "");
          var pct = Math.round(((i + 1) / steps.length) * 100);
          if (progress) progress.setAttribute("aria-valuenow", String(pct));
          if (fill) fill.style.width = pct + "%";
          if (mini) mini.style.width = pct + "%";
          i += 1;
          timer = setTimeout(tick, STEP_MS);
        } else {
          steps[steps.length - 1].classList.remove("is-active");
          steps[steps.length - 1].classList.add("is-done");
          setRunState("idle");
          if (statusEl) statusEl.textContent = ((window.SNPRO_I18N||{}).previewCompleteSteps||"Preview complete - %(count)s steps").replace('%(count)s', steps.length);
          if (caption) caption.textContent = (window.SNPRO_I18N||{}).readyToDownload||"Ready to download.";
          if (screen) screen.classList.remove("is-playing");
          if (runBtn) {
            runBtn.innerHTML = '<i class="bi bi-arrow-repeat" aria-hidden="true"></i> Run again';
          }
        }
      }
      tick();
    }

    tabs.forEach(function (tab) {
      tab.addEventListener("click", function () {
        selectTab(tab, false);
      });
    });
    var tablist = wf.querySelector('[role="tablist"]');
    if (tablist) {
      tablist.addEventListener("keydown", function (e) {
        var idx = tabs.indexOf(activeTab);
        var next = null;
        if (e.key === "ArrowRight") next = tabs[(idx + 1) % tabs.length];
        else if (e.key === "ArrowLeft") next = tabs[(idx - 1 + tabs.length) % tabs.length];
        else if (e.key === "Home") next = tabs[0];
        else if (e.key === "End") next = tabs[tabs.length - 1];
        if (next) {
          e.preventDefault();
          selectTab(next, true);
        }
      });
    }
    if (runBtn) runBtn.addEventListener("click", runPreview);
    wf.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && running) {
        stopPreview("Stopped");
        if (runBtn) runBtn.focus();
      }
    });
    selectTab(activeTab, false);
  }

  /* ------------------------------------------------ ambient loop pause */
  // The film strip is the only continuous loop; stop it when it isn't
  // visible (off-screen or tab hidden) so it costs nothing in the background.
  var strip = document.querySelector(".film-strip");
  if (strip && "IntersectionObserver" in window) {
    var onScreen = true;
    new IntersectionObserver(function (entries) {
      onScreen = entries[0].isIntersecting;
      strip.classList.toggle("is-paused", !onScreen || document.hidden);
    }, { threshold: 0.05 }).observe(strip);
    document.addEventListener("visibilitychange", function () {
      strip.classList.toggle("is-paused", !onScreen || document.hidden);
    });
  }

  /* ------------------------------------------------ before/after slider */
  document.querySelectorAll("[data-compare]").forEach(function (compare) {
    var range = compare.parentElement.querySelector(".compare-range");
    if (!range) return;

    function setPos(percent) {
      var clamped = Math.max(0, Math.min(100, percent));
      compare.style.setProperty("--pos", clamped + "%");
      range.value = String(Math.round(clamped));
    }

    range.addEventListener("input", function () {
      setPos(parseFloat(range.value));
    });

    compare.addEventListener("pointerdown", function (e) {
      var rect = compare.getBoundingClientRect();
      setPos(((e.clientX - rect.left) / rect.width) * 100);
      compare.setPointerCapture(e.pointerId);
    });
    compare.addEventListener("pointermove", function (e) {
      if (e.buttons !== 1) return;
      var rect = compare.getBoundingClientRect();
      setPos(((e.clientX - rect.left) / rect.width) * 100);
    });
  });
})();
