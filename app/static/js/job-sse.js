/* SNPro job live updates.
 * Uses REAL backend status via existing SSE (/events) + JSON (/status.json).
 * No fabricated progress. Honest indeterminate when no percentage is reported.
 * Single connection, no duplicates, stops after terminal state, safe fallback, reduced-motion safe.
 */
(function () {
  var el = document.getElementById("jobStatusRoot");
  if (!el) return;

  var jobId = el.dataset.jobId;
  var eventsUrl = "/tools/job/" + jobId + "/events";
  var statusUrl = "/tools/job/" + jobId + "/status.json";

  var bar = document.getElementById("jobProgressBar");
  var pill = document.getElementById("jobStatusPill");
  var msg = document.getElementById("jobMessage");
  var stageEl = document.getElementById("jobStage");
  var downloadWrap = document.getElementById("jobDownloadWrap");
  var cancelWrap = document.getElementById("jobCancelWrap");
  var stepper = document.getElementById("jobStepper");
  var retryBtn = document.getElementById("jobRetryBtn");
  var againWrap = document.getElementById("jobAgainWrap");
  var staleBanner = document.getElementById("jobStaleBanner");
  var elapsedEl = document.getElementById("jobElapsed");
  var downloadLink = document.querySelector("#jobDownloadWrap a.btn-accent");

  var TERMINAL = { success: true, failure: true, cancelled: true };
  var LABEL = { pending: "Queued", running: "Processing", cancelling: "Cancelling", success: "Completed", failure: "Failed", cancelled: "Cancelled" };

  function shortDuration(totalSeconds) {
    var s = Math.max(0, Math.floor(totalSeconds || 0));
    if (s < 60) return s + "s";
    var m = Math.floor(s / 60);
    if (m < 60) return m + "m " + (s % 60 < 10 ? "0" : "") + (s % 60) + "s";
    return Math.floor(m / 60) + "h " + (m % 60) + "m";
  }

  var terminal = false;
  var polling = false;
  var pollTimer = null;
  var es = null;
  var errorCount = 0;
  // Local 1s tick between server updates so "Elapsed" feels live; resynced on
  // every SSE/poll frame and stopped at terminal state.
  var elapsedBase = parseFloat(el.dataset.elapsed || "0") || 0;
  var elapsedStamp = Date.now();
  var elapsedTimer = setInterval(function () {
    if (terminal || document.hidden || !elapsedEl) return;
    elapsedEl.textContent = shortDuration(elapsedBase + (Date.now() - elapsedStamp) / 1000);
  }, 1000);

  function prefersReducedMotion() {
    return window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  }

  function render(data) {
    if (!data) return false;
    var status = data.status || "pending";

    var pct = typeof data.progress === "number" ? data.progress : 0;
    if (status === "success") pct = 100;
    if (bar) {
      bar.style.width = pct + "%";
      bar.setAttribute("aria-valuenow", pct);
    }
    if (stepper) stepper.style.setProperty("--job-progress", String(pct));
    if (msg) msg.textContent = data.message || "";
    if (elapsedEl && typeof data.age_seconds === "number") {
      elapsedBase = data.age_seconds;
      elapsedStamp = Date.now();
      elapsedEl.textContent = shortDuration(data.age_seconds);
    }
    if (staleBanner) {
      staleBanner.hidden = !data.is_stale;
      var staleCopy = staleBanner.querySelector("[data-stale-copy]");
      if (data.is_stale && staleCopy) {
        staleCopy.textContent = "This job has been active for " + shortDuration(data.age_seconds) + ", longer than the usual " + Math.round((data.timeout_seconds || 0) / 60) + " min for this tool.";
      }
    }
    if (pill) {
      pill.textContent = LABEL[status] || status;
      pill.className = "status-pill job-pill " + status;
    }
    if (stageEl && data.stage) stageEl.textContent = data.stage;

    var track = bar ? bar.closest(".progress-snpro") : null;
    if (track) track.classList.toggle("is-active", !TERMINAL[status] && !prefersReducedMotion());

    var active = !TERMINAL[status];
    if (downloadWrap) downloadWrap.classList.toggle("d-none", !(status === "success" && data.has_result));
    if (status === "success" && data.has_result) {
      if (downloadLink && data.download_url) downloadLink.href = data.download_url;
      if (window.SNProRenderResult && data.preview_url) {
        window.SNProRenderResult(data.result_kind || "", data.preview_url);
      }
    }
    if (cancelWrap) cancelWrap.classList.toggle("d-none", !active);
    if (retryBtn) retryBtn.classList.toggle("d-none", !(status === "failure" || status === "cancelled"));
    if (againWrap) againWrap.classList.toggle("d-none", status !== "success");

    if (stepper) {
      var steps = stepper.querySelectorAll(".step-item");
      steps.forEach(function (step) {
        var name = step.dataset.stage;
        step.classList.remove("active", "done", "failed");
        if (status === "failure" || status === "cancelled") {
          if (name === "queued") step.classList.add("done");
          else step.classList.add("failed");
        } else if (status === "success") {
          step.classList.add("done");
        } else if (status === "running") {
          if (name === "queued") step.classList.add("done");
          else if (name === "processing") step.classList.add("active");
        } else {
          if (name === "queued") step.classList.add("active");
        }
      });
    }

    var done = TERMINAL[status] === true;
    if (done) {
      document.title = (LABEL[status] || status) + " · Job #" + jobId + " · SNPro";
      stopAll();
    }
    return done;
  }

  function stopAll() {
    terminal = true;
    if (elapsedTimer) { clearInterval(elapsedTimer); elapsedTimer = null; }
    if (es) { try { es.close(); } catch (e) {} es = null; }
    if (pollTimer) { clearTimeout(pollTimer); pollTimer = null; }
    polling = false;
  }

  function startPolling() {
    if (terminal || polling) return;
    polling = true;
    function poll() {
      if (terminal) return;
      fetch(statusUrl, { headers: { Accept: "application/json" } })
        .then(function (res) {
          if (res.status === 429) { pollTimer = setTimeout(poll, 10000); return null; }
          if (!res.ok) throw new Error("status " + res.status);
          return res.json();
        })
        .then(function (data) {
          if (terminal || !data) return;
          var done = render(data);
          if (!done) pollTimer = setTimeout(poll, 5000);
        })
        .catch(function () {
          if (!terminal) pollTimer = setTimeout(poll, 5000);
        });
    }
    poll();
  }

  function startStream() {
    if (terminal || es || polling) return;
    if (!("EventSource" in window)) { startPolling(); return; }
    try {
      es = new EventSource(eventsUrl);
    } catch (e) { startPolling(); return; }

    es.onmessage = function (event) {
      try {
        var data = JSON.parse(event.data);
        if (data.message && String(data.message).indexOf("Stream lifetime cap reached") !== -1) {
          // server closes stream at cap; fall back to polling without counting as error
          if (es) { try { es.close(); } catch (e) {} es = null; }
          if (!terminal) startPolling();
          return;
        }
        render(data);
      } catch (e) { /* ignore malformed frames */ }
    };
    es.onerror = function () {
      errorCount++;
      if (es && es.readyState === EventSource.CLOSED) {
        es = null;
        if (!terminal) startPolling();
        return;
      }
      if (errorCount >= 3) {
        if (es) { try { es.close(); } catch (e) {} es = null; }
        if (!terminal) startPolling();
      }
    };
  }

  // Don't open a live connection if already terminal on load.
  var initial = pill ? (pill.textContent || "").trim().toLowerCase() : "";
  var initialStatus = initial === "queued" ? "pending" : initial === "processing" ? "running" : initial === "completed" ? "success" : initial === "failed" ? "failure" : initial === "cancelled" ? "cancelled" : initial;
  if (TERMINAL[initialStatus]) {
    terminal = true;
    if (elapsedTimer) { clearInterval(elapsedTimer); elapsedTimer = null; }
    return;
  }

  startStream();

  window.addEventListener("pagehide", stopAll);
})();
