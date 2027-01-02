/* Keeps active job status pills in History fresh using the existing
 * /tools/job/<id>/status.json endpoint. No fabricated state: only rows that
 * the server rendered as active are polled, and polling stops once none remain.
 */
(function () {
  "use strict";
  var I18N = window.SNPRO_I18N || {};
  var LABEL = {
    pending: I18N.queued || "Queued", running: I18N.processing || "Processing", cancelling: I18N.cancelling || "Cancelling",
    success: I18N.completed || "Completed", failure: I18N.failed || "Failed", cancelled: I18N.cancelled || "Cancelled"
  };
  var TERMINAL = { success: true, failure: true, cancelled: true };
  var timer = null;

  function pollActive() {
    var rows = Array.prototype.slice.call(document.querySelectorAll('[data-job-row][data-live="1"]'));
    if (!rows.length) {
      if (timer) { clearInterval(timer); timer = null; }
      return;
    }
    rows.forEach(function (row) {
      var id = row.getAttribute("data-job-row");
      var pill = document.getElementById("historyStatus-" + id);
      fetch("/tools/job/" + encodeURIComponent(id) + "/status.json", { headers: { Accept: "application/json" } })
        .then(function (r) { return r.ok ? r.json() : null; })
        .then(function (data) {
          if (!data || !pill) return;
          var status = data.status || "pending";
          pill.className = "status-pill " + status;
          pill.textContent = LABEL[status] || status;
          if (TERMINAL[status]) row.setAttribute("data-live", "0");
        })
        .catch(function () { /* keep last known status; next tick retries */ });
    });
  }

  document.addEventListener("DOMContentLoaded", function () {
    if (!document.querySelector('[data-job-row][data-live="1"]')) return;
    pollActive();
    timer = window.setInterval(pollActive, 8000);
    window.addEventListener("pagehide", function () {
      if (timer) { clearInterval(timer); timer = null; }
    });
  });
})();
