/* SNPro workflow enhancements shared by every tool page and the job page.
 * Kept dependency-free so it works under the strict CSP (no inline handlers).
 */
(function () {
  "use strict";

  function onReady(fn) {
    if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", fn);
    else fn();
  }

  /* ---------------- Character counters ---------------- */
  function setupCounters() {
    document.querySelectorAll("textarea[maxlength], input[maxlength]").forEach(function (field) {
      var wrap = field.closest(".mb-3, .mb-4, .tool-field") || field.parentElement;
      var counter = wrap ? wrap.querySelector(".char-counter") : null;
      if (!counter) {
        counter = document.createElement("span");
        counter.className = "char-counter";
        var meta = wrap ? wrap.querySelector(".field-meta") : null;
        if (meta) meta.appendChild(counter);
        else if (field.parentElement) field.parentElement.appendChild(counter);
      }
      var max = parseInt(field.getAttribute("maxlength"), 10) || 0;
      function update() {
        var len = field.value.length;
        counter.textContent = max ? len + " / " + max : String(len);
        counter.classList.toggle("is-near", max > 0 && len >= max * 0.9 && len < max);
        counter.classList.toggle("is-over", max > 0 && len > max);
      }
      field.addEventListener("input", update);
      update();
    });
  }

  /* ---------------- Browser speech preview (TTS) ---------------- */
  function setupTtsPreview() {
    var btn = document.querySelector("[data-tts-preview]");
    if (!btn || !("speechSynthesis" in window)) return;
    var text = document.getElementById("text");
    var lang = document.getElementById("lang");
    var status = document.getElementById("ttsPreviewStatus");
    btn.addEventListener("click", function () {
      var value = text ? text.value.trim() : "";
      if (!value) {
        if (status) status.textContent = "Type some text first.";
        if (text) text.focus();
        return;
      }
      try { window.speechSynthesis.cancel(); } catch (e) {}
      var utter = new SpeechSynthesisUtterance(value.slice(0, 600));
      utter.lang = (lang && lang.value) || "en";
      var slow = document.getElementById("slow");
      utter.rate = slow && slow.checked ? 0.8 : 1;
      utter.onstart = function () { btn.setAttribute("aria-pressed", "true"); if (status) status.textContent = "Previewing in your browser…"; };
      utter.onend = function () { btn.setAttribute("aria-pressed", "false"); if (status) status.textContent = "Preview finished."; };
      utter.onerror = function () { btn.setAttribute("aria-pressed", "false"); if (status) status.textContent = "This browser could not preview speech."; };
      window.speechSynthesis.speak(utter);
    });
  }

  /* ---------------- Required-field validation + single submit ---------------- */
  function setupForms() {
    document.querySelectorAll("form.tool-form").forEach(function (form) {
      form.addEventListener("submit", function (e) {
        if (!form.checkValidity()) {
          form.reportValidity();
          e.preventDefault();
          return;
        }
        form.classList.add("is-submitting");
        var buttons = form.querySelectorAll('button[type="submit"], input[type="submit"]');
        buttons.forEach(function (btn) {
          if (!btn.dataset.originalHtml) btn.dataset.originalHtml = btn.innerHTML;
          btn.disabled = true;
          btn.setAttribute("aria-busy", "true");
        });
        // Show the spinner on the button the user actually pressed.
        var target = e.submitter && e.submitter.tagName === "BUTTON"
          ? e.submitter
          : form.querySelector('.tool-actionbar button[type="submit"]') || buttons[0];
        if (target) {
          target.innerHTML = '<span class="spinner-border spinner-border-sm me-2" role="status" aria-hidden="true"></span>Processing…';
        }
      });

      // Power-user shortcut: Ctrl/Cmd+Enter runs the tool from anywhere in
      // the form (requestSubmit keeps validation + the spinner above).
      form.addEventListener("keydown", function (e) {
        if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
          e.preventDefault();
          if (typeof form.requestSubmit === "function") form.requestSubmit();
        }
      });
    });
  }

  /* ---------------- Copy buttons ---------------- */
  function copyText(text) {
    if (navigator.clipboard && window.isSecureContext) return navigator.clipboard.writeText(text);
    return new Promise(function (resolve, reject) {
      var ta = document.createElement("textarea");
      ta.value = text;
      ta.setAttribute("readonly", "");
      ta.style.position = "fixed";
      ta.style.opacity = "0";
      document.body.appendChild(ta);
      ta.select();
      try { document.execCommand("copy") ? resolve() : reject(new Error("copy failed")); }
      catch (err) { reject(err); }
      finally { document.body.removeChild(ta); }
    });
  }

  function setupCopyButtons() {
    document.querySelectorAll("[data-copy-target]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var target = document.querySelector(btn.getAttribute("data-copy-target"));
        if (!target) return;
        var text = "value" in target ? target.value : target.textContent;
        copyText(text || "").then(function () {
          btn.classList.add("is-copied");
          var old = btn.innerHTML;
          btn.innerHTML = '<i class="bi bi-check2" aria-hidden="true"></i> Copied';
          window.setTimeout(function () { btn.classList.remove("is-copied"); btn.innerHTML = old; }, 1800);
        }).catch(function () {});
      });
    });
  }

  /* ---------------- Job page: elapsed, health, stale, preview ---------------- */
  function humanDuration(totalSeconds) {
    var s = Math.max(0, Math.floor(totalSeconds));
    if (s < 60) return s + "s";
    var m = Math.floor(s / 60);
    var rem = s % 60;
    if (m < 60) return m + "m " + (rem < 10 ? "0" : "") + rem + "s";
    var h = Math.floor(m / 60);
    return h + "h " + (m % 60) + "m";
  }

  function ensurePreviewHost() {
    var host = document.getElementById("jobResultPreview");
    if (host) return host;
    var actions = document.querySelector(".job-actions");
    if (!actions || !actions.parentNode) return null;
    host = document.createElement("div");
    host.id = "jobResultPreview";
    host.className = "job-result-preview";
    actions.parentNode.insertBefore(host, actions);
    return host;
  }

  function renderResult(kind, url) {
    if (!kind || !url) return;
    var preview = ensurePreviewHost();
    if (!preview) return;
    preview.dataset.url = url;
    preview.dataset.kind = kind;
    preview.textContent = "";

    if (kind === "audio" || kind === "video" || kind === "image") {
      var media;
      if (kind === "image") {
        media = document.createElement("img");
        media.alt = "Generated result preview";
      } else {
        media = document.createElement(kind);
        media.controls = true;
      }
      media.src = url;
      preview.appendChild(media);
    } else if (kind === "text") {
      fetch(url).then(function (r) { return r.ok ? r.text() : null; }).then(function (text) {
        if (text === null) return;
        // A textarea (not a <pre>) so the on-device AI assist can clean up
        // transcripts and you can edit before copying.
        var area = document.createElement("textarea");
        area.className = "form-control job-text-result";
        area.rows = 10;
        area.value = text.slice(0, 12000);
        area.setAttribute("aria-label", "Result text");
        area.setAttribute("data-ai-assist", "clean,shorten");
        preview.appendChild(area);
        if (window.SNProAiAssist) window.SNProAiAssist.enhance(area);
        var copyBtn = document.createElement("button");
        copyBtn.type = "button";
        copyBtn.className = "btn btn-outline-snpro btn-sm mt-2";
        copyBtn.innerHTML = '<i class="bi bi-clipboard" aria-hidden="true"></i> Copy text';
        copyBtn.addEventListener("click", function () {
          copyText(area.value).then(function () {
            copyBtn.innerHTML = '<i class="bi bi-check2" aria-hidden="true"></i> Copied';
            window.setTimeout(function () { copyBtn.innerHTML = '<i class="bi bi-clipboard" aria-hidden="true"></i> Copy text'; }, 1600);
          });
        });
        preview.appendChild(copyBtn);
      }).catch(function () {});
    } else if (kind === "pdf") {
      var link = document.createElement("a");
      link.href = url;
      link.target = "_blank";
      link.rel = "noopener";
      link.className = "btn btn-outline-snpro btn-sm";
      link.innerHTML = '<i class="bi bi-file-earmark-pdf" aria-hidden="true"></i> Open PDF';
      preview.appendChild(link);
    }
  }

  window.SNProRenderResult = renderResult;

  function setupJobPage() {
    var root = document.getElementById("jobStatusRoot");
    if (!root) return;

    var timeout = parseInt(root.dataset.timeout || "0", 10);
    var baseElapsed = parseInt(root.dataset.elapsed || "0", 10);
    var shownAt = Date.now();
    var elapsedEl = document.getElementById("jobElapsed");
    var staleEl = document.getElementById("jobStaleBanner");
    var active = root.dataset.active === "1";

    function tick() {
      // Use the server-measured elapsed time as the base; only increase it while
      // the job is active. Finished jobs keep a frozen, truthful duration.
      var seconds = baseElapsed + (active ? (Date.now() - shownAt) / 1000 : 0);
      if (elapsedEl) elapsedEl.textContent = humanDuration(seconds);
      if (staleEl) {
        var stale = active && timeout > 0 && seconds > timeout;
        staleEl.hidden = !stale;
        if (stale) {
          var mins = Math.round(timeout / 60);
          var copy = staleEl.querySelector("[data-stale-copy]");
          if (copy) copy.textContent = "This job has been active for " + humanDuration(seconds) + ", longer than the usual " + mins + " min for this tool.";
        }
      }
    }
    tick();
    if (active) window.setInterval(tick, 1000);

    // Worker health is fetched once; it is advisory, never fabricated.
    var healthEl = document.getElementById("jobWorkerHealth");
    if (healthEl) {
      fetch("/healthz", { headers: { Accept: "application/json" } })
        .then(function (r) { return r.ok ? r.json() : null; })
        .then(function (data) {
          if (!data) return;
          var ok = data.worker_status === "ok";
          healthEl.textContent = ok ? "Worker online" : "Worker unavailable";
          healthEl.classList.toggle("is-ok", ok);
          healthEl.classList.toggle("is-bad", !ok);
        })
        .catch(function () {
          healthEl.textContent = "Worker status unknown";
        });
    }

    var preview = document.getElementById("jobResultPreview");
    if (preview && preview.dataset.url) {
      renderResult(preview.dataset.kind || "", preview.dataset.url);
    }
  }

  onReady(function () {
    setupCounters();
    setupTtsPreview();
    setupForms();
    setupCopyButtons();
    setupJobPage();
  });
})();
