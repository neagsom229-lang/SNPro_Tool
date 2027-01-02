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
  var connectionEl = document.getElementById("jobConnection");
  var connectionText = document.getElementById("jobConnectionText");

  function setConnection(state, text) {
    if (!connectionEl) return;
    connectionEl.hidden = false;
    connectionEl.className = "job-connection " + state;
    if (connectionText) connectionText.textContent = text;
  }

  var TERMINAL = { success: true, failure: true, cancelled: true };
  var LABEL = { pending: "Queued", running: "Processing", cancelling: "Cancelling", success: "Completed", failure: "Failed", cancelled: "Cancelled" };
  // Keeps the explanatory callout and error detail in lockstep with the live
  // status pill, so a page opened while "Queued" never shows stale copy after
  // the worker starts, finishes, or fails the job.
  var STATE = {
    pending: ["queued", "status", "bi bi-hourglass-split", "Queued", "Waiting for a worker. It starts automatically — no action needed."],
    running: ["processing", "status", "bi bi-arrow-repeat", "Processing", "We're working on your file. Progress below is reported by the worker; it stays indeterminate when no percentage is available."],
    cancelling: ["processing", "status", "bi bi-x-circle", "Cancelling", "Stopping this job as requested. Any partial files are cleaned up."],
    success: ["completed", "status", "bi bi-check2-circle", "Completed", "Your result is ready."],
    failure: ["failed", "alert", "bi bi-exclamation-octagon", "Failed", "See the error below."],
    cancelled: ["failed", "status", "bi bi-slash-circle", "Cancelled", "This job was cancelled. No further processing will run."]
  };
  var stateBanner = document.getElementById("jobStateBanner");
  var errorBanner = document.getElementById("jobErrorBanner");
  var errorTitle = document.getElementById("jobErrorTitle");
  var errorText = document.getElementById("jobErrorText");
  var step3Label = document.getElementById("jobStep3Label");
  var lastStatus = null;

  function syncStatusCopy(status, data) {
    if (status === lastStatus) {
      if (errorBanner && !errorBanner.hidden && status === "failure" && data.message) {
        errorText.textContent = data.message;
      }
      return;
    }
    lastStatus = status;
    var spec = STATE[status] || STATE.pending;
    if (stateBanner) {
      stateBanner.className = "job-state " + spec[0];
      stateBanner.setAttribute("role", spec[1]);
      var icon = stateBanner.querySelector("i");
      if (icon) icon.className = spec[2];
      var strong = stateBanner.querySelector("strong");
      if (strong) strong.textContent = spec[3];
      var body = stateBanner.querySelector("p");
      if (body) body.textContent = spec[4];
    }
    if (step3Label) {
      step3Label.textContent = status === "failure" ? "3. Failed" : status === "cancelled" ? "3. Cancelled" : "3. Complete";
    }
    if (errorBanner) {
      var showError = status === "failure" || status === "cancelled";
      errorBanner.hidden = !showError;
      errorBanner.classList.toggle("d-none", !showError);
      errorBanner.classList.toggle("alert-danger", status === "failure");
      errorBanner.classList.toggle("alert-secondary", status === "cancelled");
      errorBanner.setAttribute("role", status === "cancelled" ? "status" : "alert");
      if (errorTitle) errorTitle.textContent = status === "cancelled" ? "Cancelled:" : "Error:";
      if (errorText) errorText.textContent = (data.message || (status === "cancelled" ? "Job cancelled by user." : "An unknown error occurred."));
    }
  }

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
    // Status-less frames (e.g. heartbeat messages) must not reset the
    // current status UI back to "Queued"; only stage changes apply.
    if (data.status === undefined || data.status === null) {
      if (data.stage && stageEl) {
        stageEl.textContent = data.stage;
        var stageRow = document.getElementById("jobStageRow");
        if (stageRow) stageRow.hidden = false;
      }
      return false;
    }
    var status = data.status || "pending";

    var pct = typeof data.progress === "number" ? data.progress : 0;
    if (status === "success") pct = 100;
    if (bar) {
      bar.setAttribute("aria-valuenow", pct);
    }
    var progStyle = document.getElementById("jobProgressStyle");
    if (progStyle) {
      progStyle.textContent = "#jobProgressBar{width:" + pct + "%}#jobStepper{--job-progress:" + pct + "}";
    } else {
      // No nonce'd style element available; avoid inline-style CSP violation.
      if (stepper) stepper.setAttribute("data-progress", String(pct));
    }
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
    syncStatusCopy(status, data);
    var stageRow = document.getElementById("jobStageRow");
    if (stageEl && data.stage) {
      stageEl.textContent = data.stage;
      if (stageRow) stageRow.hidden = false;
    }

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
        } else if (status === "running" || status === "cancelling") {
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
      setConnection("is-ok", "Up to date");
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
    setConnection("is-reconnecting", "Checking status…");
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
          setConnection("is-live", "Live status");
          var done = render(data);
          if (!done) pollTimer = setTimeout(poll, 5000);
        })
        .catch(function () {
          if (!terminal) {
            setConnection("is-offline", "Connection lost — retrying");
            pollTimer = setTimeout(poll, 5000);
          }
        });
    }
    poll();
  }

  function startStream() {
    if (terminal || es || polling) return;
    if (!("EventSource" in window)) { startPolling(); return; }
    try {
      es = new EventSource(eventsUrl);
      setConnection("is-live", "Live updates");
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
        setConnection("is-live", "Live updates");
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
        setConnection("is-reconnecting", "Reconnecting…");
        if (es) { try { es.close(); } catch (e) {} es = null; }
        if (!terminal) startPolling();
      }
    };
  }

  // Don't open a live connection if already terminal on load.
  var initial = pill ? (pill.textContent || "").trim().toLowerCase() : "";
  var initialStatus = initial === "queued" ? "pending" : initial === "processing" ? "running" : initial === "completed" ? "success" : initial === "failed" ? "failure" : initial === "cancelled" ? "cancelled" : initial;
  lastStatus = initialStatus;
  if (TERMINAL[initialStatus]) {
    terminal = true;
    if (connectionEl) connectionEl.hidden = true;
    if (elapsedTimer) { clearInterval(elapsedTimer); elapsedTimer = null; }
    return;
  }

  startStream();

  window.addEventListener("pagehide", stopAll);
})();
