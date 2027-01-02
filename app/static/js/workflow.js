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
        if (status) status.textContent = (window.SNPRO_I18N||{}).typeSomeText||"Type some text first.";
        if (text) text.focus();
        return;
      }
      try { window.speechSynthesis.cancel(); } catch (e) {}
      var utter = new SpeechSynthesisUtterance(value.slice(0, 600));
      utter.lang = (lang && lang.value) || "en";
      var slow = document.getElementById("slow");
      utter.rate = slow && slow.checked ? 0.8 : 1;
      utter.onstart = function () { btn.setAttribute("aria-pressed", "true"); if (status) status.textContent = "Previewing in your browser…"; };
      utter.onend = function () { btn.setAttribute("aria-pressed", "false"); if (status) status.textContent = (window.SNPRO_I18N||{}).previewFinished||"Preview finished."; };
      utter.onerror = function () { btn.setAttribute("aria-pressed", "false"); if (status) status.textContent = (window.SNPRO_I18N||{}).previewSpeechUnavailable||"This browser could not preview speech."; };
      window.speechSynthesis.speak(utter);
    });
  }

  /* ---------------- Associate field hints with their controls ----------------
   * Tool templates place help text in .form-text / small <small> near the
   * control. Linking via aria-describedby makes every hint available to AT
   * without editing 16 templates individually. */
  function setupHintAssociations() {
    document.querySelectorAll("form.tool-form").forEach(function (form) {
      form.querySelectorAll(".upload-dropzone, .mb-3, .mb-4, .tool-field").forEach(function (wrap) {
        var hint = wrap.querySelector(".form-text, small.text-secondary, small.text-dim, .dropzone-hint");
        if (!hint) return;
        if (!hint.id) hint.id = "hint-" + Math.random().toString(36).slice(2, 10);
        var control = wrap.querySelector("input:not([type=hidden]), select, textarea") ||
          (wrap.dataset.for ? document.getElementById(wrap.dataset.for) : null);
        if (!control) return;
        var ids = (control.getAttribute("aria-describedby") || "").split(/\s+/).filter(Boolean);
        if (ids.indexOf(hint.id) === -1) {
          ids.push(hint.id);
          control.setAttribute("aria-describedby", ids.join(" "));
        }
      });
    });
  }

  /* ---------------- Review summary before submit ----------------
   * Shows exactly what will be sent (files + changed options) so the user can
   * confirm before the single primary action. Never invents state. */
  function humanSize(bytes) {
    var units = ["B", "KB", "MB", "GB"];
    var i = 0, n = bytes;
    while (n >= 1024 && i < units.length - 1) { n /= 1024; i += 1; }
    return n.toFixed(n >= 10 || i === 0 ? 0 : 1) + " " + units[i];
  }

  function setupReviewSummary() {
    var form = document.querySelector("form.tool-form");
    var host = document.getElementById("toolReview");
    if (!form || !host) return;

    var controls = Array.prototype.slice.call(form.querySelectorAll("input, select, textarea"))
      .filter(function (f) { return f.type !== "hidden" && f.type !== "submit" && f.type !== "button"; });

    function labelFor(control) {
      var label = control.id ? form.querySelector('label[for="' + control.id + '"]') : null;
      if (!label) label = control.closest("label");
      return label ? label.textContent.trim().replace(/\s+/g, " ").slice(0, 48) : control.name;
    }

    function render() {
      var rows = [];
      var files = Array.prototype.slice.call(form.querySelectorAll('input[type="file"]'));
      files.forEach(function (f) {
        if (f.files && f.files.length) {
          var names = Array.prototype.slice.call(f.files).map(function (file) {
            return file.name + " (" + humanSize(file.size) + ")";
          });
          var fl = labelFor(f) || "Files";
          rows.push({ label: fl, value: names.join(", ").slice(0, 160) });
        }
      });
      controls.forEach(function (f) {
        if (f.type === "file" || f.disabled) return;
        var label = labelFor(f);
        var value = "";
        if (f.type === "checkbox" || f.type === "radio") {
          if (!f.checked) return;
          value = f.value && f.value !== "on" ? f.value : "On";
        } else {
          value = String(f.value || "").trim();
          if (!value) return;
          if (f.tagName === "SELECT") {
            var opt = f.selectedOptions && f.selectedOptions[0];
            if (opt) value = opt.textContent.trim();
          }
          if (f.tagName === "TEXTAREA" || f.type === "text" || f.type === "url") {
            value = value.length > 72 ? value.slice(0, 72) + "…" : value;
          }
        }
        rows.push({ label: label, value: value.slice(0, 100) });
      });

      if (!rows.length) { host.hidden = true; host.textContent = ""; return; }
      host.hidden = false;
      host.textContent = "";
      var title = document.createElement("p");
      title.className = "tool-review-title";
      title.innerHTML = '<i class="bi bi-clipboard-check" aria-hidden="true"></i> ' + ((window.SNPRO_I18N||{}).readyToSubmit||'Ready to submit');
      var list = document.createElement("dl");
      list.className = "tool-review-list";
      rows.slice(0, 8).forEach(function (row) {
        var pair = document.createElement("div");
        var dt = document.createElement("dt"); dt.textContent = row.label;
        var dd = document.createElement("dd"); dd.textContent = row.value;
        pair.appendChild(dt); pair.appendChild(dd); list.appendChild(pair);
      });
      host.appendChild(title);
      host.appendChild(list);
    }

    form.addEventListener("input", render);
    form.addEventListener("change", render);
    render();
  }

  /* ---------------- Live workflow stepper ---------------- */
  function setupWorkflowSteps() {
    var steps = document.querySelectorAll("[data-wf-steps] .wf-step");
    if (!steps.length) return;
    var form = document.querySelector("form.tool-form");
    if (!form) return;

    function setState(current) {
      steps.forEach(function (step, idx) {
        var num = idx + 1;
        step.classList.toggle("is-done", num < current);
        step.classList.toggle("is-active", num === current);
      });
    }

    // Compare against initial values so a select that already has a default
    // option does not falsely mark step 1 complete before the user does anything.
    var fields = Array.prototype.slice.call(form.querySelectorAll("input:not([type=file]):not([type=hidden]):not([type=submit]), textarea, select"));
    var initial = fields.map(function (f) {
      return (f.type === "checkbox" || f.type === "radio") ? f.checked : String(f.value || "").trim();
    });
    function currentValue(f) {
      return (f.type === "checkbox" || f.type === "radio") ? f.checked : String(f.value || "").trim();
    }
    function hasInput() {
      var files = Array.prototype.slice.call(form.querySelectorAll('input[type="file"]'));
      if (files.some(function (f) { return f.files && f.files.length; })) return true;
      return fields.some(function (f, i) { return !f.disabled && currentValue(f) !== initial[i]; });
    }

    function refresh() { setState(hasInput() ? 2 : 1); }
    form.addEventListener("input", refresh);
    form.addEventListener("change", refresh);
    form.addEventListener("submit", function () { setState(3); });
    refresh();
  }

  /* ---------------- Required-field validation + single submit ---------------- */
  function setupForms() {
    document.querySelectorAll("form.tool-form").forEach(function (form) {
      form.addEventListener("submit", function (e) {
        if (!form.checkValidity()) {
          var invalid = Array.prototype.slice.call(form.querySelectorAll(":invalid"));
          invalid.forEach(function (field) {
            field.classList.add("is-invalid");
            field.setAttribute("aria-invalid", "true");
          });
          if (invalid[0]) invalid[0].focus();
          form.reportValidity();
          e.preventDefault();
          return;
        }
        form.querySelectorAll(".is-invalid").forEach(function (field) {
          field.classList.remove("is-invalid");
          field.removeAttribute("aria-invalid");
        });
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

      function clearInvalid(e) {
        var field = e.target;
        if (field && field.classList && field.classList.contains("is-invalid") && field.checkValidity()) {
          field.classList.remove("is-invalid");
          field.removeAttribute("aria-invalid");
        }
      }
      form.addEventListener("input", clearInvalid);
      form.addEventListener("change", clearInvalid);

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
          btn.innerHTML = '<i class="bi bi-check2" aria-hidden="true"></i> ' + ((window.SNPRO_I18N||{}).copiedShort||'Copied');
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
        copyBtn.innerHTML = '<i class="bi bi-clipboard" aria-hidden="true"></i> ' + ((window.SNPRO_I18N||{}).copyText||'Copy text');
        copyBtn.addEventListener("click", function () {
          copyText(area.value).then(function () {
            copyBtn.innerHTML = '<i class="bi bi-check2" aria-hidden="true"></i> ' + ((window.SNPRO_I18N||{}).copiedShort||'Copied');
            window.setTimeout(function () { copyBtn.innerHTML = '<i class="bi bi-clipboard" aria-hidden="true"></i> ' + ((window.SNPRO_I18N||{}).copyText||'Copy text'); }, 1600);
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
          if (copy) copy.textContent = ((window.SNPRO_I18N||{}).jobActiveLonger||"This job has been active for %(elapsed)s, longer than the usual %(mins)s min for this tool.").replace('%(elapsed)s', humanDuration(seconds)).replace('%(mins)s', mins);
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
          healthEl.textContent = ok ? ((window.SNPRO_I18N||{}).workerOnline||"Worker online") : ((window.SNPRO_I18N||{}).workerUnavailable||"Worker unavailable");
          healthEl.classList.toggle("is-ok", ok);
          healthEl.classList.toggle("is-bad", !ok);
        })
        .catch(function () {
          healthEl.textContent = (window.SNPRO_I18N||{}).workerStatusUnknown||"Worker status unknown";
        });
    }

    var preview = document.getElementById("jobResultPreview");
    if (preview && preview.dataset.url) {
      renderResult(preview.dataset.kind || "", preview.dataset.url);
    }
  }

  onReady(function () {
    setupCounters();
    setupHintAssociations();
    setupReviewSummary();
    setupTtsPreview();
    setupWorkflowSteps();
    setupForms();
    setupCopyButtons();
    setupJobPage();
  });
})();
