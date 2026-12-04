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

  var TERMINAL = { success: true, failure: true, cancelled: true };
  var LABEL = { pending: "Queued", running: "Processing", success: "Completed", failure: "Failed", cancelled: "Cancelled" };

  var terminal = false;
  var polling = false;
  var pollTimer = null;
  var es = null;
  var errorCount = 0;

  function prefersReducedMotion() {
    return window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  }

  function render(data) {
    if (!data) return false;
    var status = data.status || "pending";

    if (bar) {
      var pct = typeof data.progress === "number" ? data.progress : 0;
      bar.style.width = pct + "%";
      bar.setAttribute("aria-valuenow", pct);
    }
    if (msg) msg.textContent = data.message || "";
    if (pill) {
      pill.textContent = LABEL[status] || status;
      pill.className = "status-pill job-pill " + status;
    }
    if (stageEl && data.stage) stageEl.textContent = data.stage;

    var track = bar ? bar.closest(".progress-snpro") : null;
    if (track) track.classList.toggle("is-active", !TERMINAL[status] && !prefersReducedMotion());

    var active = !TERMINAL[status];
    if (downloadWrap) downloadWrap.classList.toggle("d-none", !(status === "success" && data.has_result));
    if (cancelWrap) cancelWrap.classList.toggle("d-none", !active);
    if (retryBtn) retryBtn.classList.toggle("d-none", !(status === "failure" || status === "cancelled"));

    if (stepper) {
      var steps = stepper.querySelectorAll(".step-item");
      steps.forEach(function (step) {
        var name = step.dataset.stage;
        step.classList.remove("active", "done", "failed");
        if (status === "failure" || status === "cancelled") {
          if (name === "done") step.classList.add("failed");
          else if (name === "queued") step.classList.add("done");
          else step.classList.add("done");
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
    if (done) stopAll();
    return done;
  }

  function stopAll() {
    terminal = true;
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
  if (TERMINAL[initialStatus]) { terminal = true; return; }

  startStream();

  window.addEventListener("pagehide", stopAll);
})();
