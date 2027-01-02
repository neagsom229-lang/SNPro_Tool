/* SNPro file input enhancement.
 * Works with <div class="upload-dropzone" data-for="inputId"> or a bare
 * <input type="file">.
 * - click / keyboard / drag-drop
 * - multi-file lists with per-file remove and reorder
 * - client-side type + size validation
 * - keeps input.files in sync (DataTransfer) so the server gets the right files
 * - submits a single "Processing…" state and restores it if validation fails
 */
(function () {
  "use strict";
  const I18N = window.SNPRO_I18N || {};
  const t = (k, d) => I18N[k] || d;
  const fmt = (s, vars) => String(s).replace(/%\((\w+)\)s/g, (_, k) => (vars && vars[k] != null ? vars[k] : ''));

  function humanSize(bytes) {
    if (bytes === null || bytes === undefined) return "";
    var units = ["B", "KB", "MB", "GB"];
    var i = 0;
    var n = bytes;
    while (n >= 1024 && i < units.length - 1) { n /= 1024; i += 1; }
    return n.toFixed(n >= 10 || i === 0 ? 0 : 1) + " " + units[i];
  }

  function humanDuration(totalSeconds) {
    var s = Math.max(0, Math.round(totalSeconds || 0));
    var m = Math.floor(s / 60);
    var rest = s % 60;
    return (m ? m + "m " : "") + rest + "s";
  }

  // Read duration / dimensions locally before uploading - the same quick
  // media facts LosslessCut shows on open, but free: no server round-trip.
  function probeMedia(file, done) {
    var kind = (file.type || "").split("/")[0];
    if (kind !== "video" && kind !== "audio" && kind !== "image") return;
    var url = URL.createObjectURL(file);
    function finish(text) {
      URL.revokeObjectURL(url);
      done(text || "");
    }
    if (kind === "image") {
      var img = new Image();
      img.onload = function () { finish(img.naturalWidth + "×" + img.naturalHeight); };
      img.onerror = function () { finish(""); };
      img.src = url;
    } else {
      var el = document.createElement(kind === "video" ? "video" : "audio");
      el.preload = "metadata";
      el.onloadedmetadata = function () {
        var parts = [];
        if (isFinite(el.duration) && el.duration > 0) parts.push(humanDuration(el.duration));
        if (el.videoWidth) parts.push(el.videoWidth + "×" + el.videoHeight);
        finish(parts.join(" · "));
      };
      el.onerror = function () { finish(""); };
      el.src = url;
    }
  }

  function allowedByAccept(file, accept) {
    if (!accept) return true;
    var name = (file.name || "").toLowerCase();
    var type = (file.type || "").toLowerCase();
    return accept.split(",").some(function (raw) {
      var rule = raw.trim().toLowerCase();
      if (!rule) return false;
      if (rule.charAt(0) === ".") return name.endsWith(rule);
      if (rule.indexOf("*") !== -1) {
        return new RegExp("^" + rule.replace(/[.+?^${}()|[\]\\]/g, "\\$&").replace(/\*/g, ".*") + "$").test(type);
      }
      return type === rule;
    });
  }

  function syncInput(input, files) {
    try {
      var dt = new DataTransfer();
      files.forEach(function (f) { dt.items.add(f); });
      input.files = dt.files;
      return true;
    } catch (e) {
      return false;
    }
  }

  function buildFileRow(file, index, total, onRemove, onMove) {
    var row = document.createElement("div");
    row.className = "dz-file-row";

    var left = document.createElement("div");
    left.className = "d-flex align-items-center gap-2 min-w-0";
    var icon = document.createElement("i");
    icon.className = "bi bi-file-earmark-check";
    icon.setAttribute("aria-hidden", "true");
    var meta = document.createElement("div");
    meta.className = "min-w-0";
    var name = document.createElement("div");
    name.className = "dz-file-name";
    name.textContent = file.name;
    var size = document.createElement("div");
    size.className = "dz-file-size";
    size.textContent = humanSize(file.size);
    meta.appendChild(name);
    meta.appendChild(size);
    var metaExtra = document.createElement("div");
    metaExtra.className = "dz-file-meta";
    meta.appendChild(metaExtra);
    probeMedia(file, function (text) {
      if (text) metaExtra.textContent = text;
    });
    left.appendChild(icon);
    left.appendChild(meta);

    var right = document.createElement("div");
    right.className = "d-flex align-items-center gap-1";

    if (total > 1) {
      var up = document.createElement("button");
      up.type = "button";
      up.className = "btn btn-sm btn-outline-secondary";
      up.setAttribute("aria-label", fmt(t('moveUp', 'Move %(name)s up'), {name: file.name}));
      up.disabled = index === 0;
      up.innerHTML = '<i class="bi bi-arrow-up" aria-hidden="true"></i>';
      up.addEventListener("click", function () { onMove(index, -1); });
      var down = document.createElement("button");
      down.type = "button";
      down.className = "btn btn-sm btn-outline-secondary";
      down.setAttribute("aria-label", fmt(t('moveDown', 'Move %(name)s down'), {name: file.name}));
      down.disabled = index === total - 1;
      down.innerHTML = '<i class="bi bi-arrow-down" aria-hidden="true"></i>';
      down.addEventListener("click", function () { onMove(index, 1); });
      right.appendChild(up);
      right.appendChild(down);
    }

    var remove = document.createElement("button");
    remove.type = "button";
    remove.className = "btn btn-sm btn-outline-danger";
    remove.setAttribute("aria-label", fmt(t('removeFile', 'Remove %(name)s'), {name: file.name}));
    remove.innerHTML = '<i class="bi bi-x-lg" aria-hidden="true"></i>';
    remove.addEventListener("click", function () { onRemove(index); });
    right.appendChild(remove);

    row.appendChild(left);
    row.appendChild(right);
    return row;
  }

  function setup(input) {
    if (input.dataset.dzReady === "1") return;
    input.dataset.dzReady = "1";

    var zone = input.closest(".upload-dropzone");
    if (!zone) {
      // Bare input: wrap it in a drop target so drag/drop still works.
      zone = document.createElement("div");
      zone.className = "upload-dropzone";
      input.parentNode.insertBefore(zone, input);
      zone.appendChild(input);
    }
    input.classList.add("d-none");

    var multiple = input.hasAttribute("multiple");
    var accept = input.getAttribute("accept") || "";
    var maxSize = parseInt(zone.dataset.maxSize || input.dataset.maxSize || "0", 10) || 0;
    var form = zone.closest("form");
    if (!maxSize && form && form.dataset.maxBytes) {
      maxSize = parseInt(form.dataset.maxBytes, 10) || 0;
    }
    var label = zone.querySelector(".dropzone-label") || zone.querySelector("p");
    // Use the visible field label as the dropzone's accessible name, so
    // keyboard and screen-reader users know which input the zone controls.
    var fieldWrap = zone.closest(".mb-3, .mb-4, .tool-field") || zone.parentElement;
    var fieldLabel = fieldWrap ? fieldWrap.querySelector('label[for="' + input.id + '"]') : null;
    if (fieldLabel && !zone.getAttribute("aria-label")) {
      zone.setAttribute("aria-label", fmt(t(multiple ? 'chooseFilesFor' : 'chooseFileFor', multiple ? 'Choose files for %(field)s' : 'Choose a file for %(field)s'), {field: fieldLabel.textContent.trim()}));
    }
    var hint = fieldWrap ? fieldWrap.querySelector(".form-text, small") : null;
    if (hint) {
      if (!hint.id) hint.id = "dz-hint-" + Math.random().toString(36).slice(2, 10);
      var described = (zone.getAttribute("aria-describedby") || "").split(/\s+/).filter(Boolean);
      if (described.indexOf(hint.id) === -1) {
        described.push(hint.id);
        zone.setAttribute("aria-describedby", described.join(" "));
      }
    }
    zone.querySelectorAll("i[class*='bi-']").forEach(function (icon) {
      if (!icon.hasAttribute("aria-hidden")) icon.setAttribute("aria-hidden", "true");
    });

    // Tell people the cap before they pick a file, instead of failing after
    // the upload finishes. The server still enforces per-tool limits.
    if (maxSize) {
      var sizeHint = zone.querySelector(".dz-max-hint");
      if (!sizeHint) {
        sizeHint = document.createElement("p");
        sizeHint.className = "dropzone-hint dz-max-hint";
        zone.appendChild(sizeHint);
      }
      sizeHint.textContent = "Upload cap: " + humanSize(maxSize) + " per request.";
    }

    var list = zone.querySelector(".dz-preview-container");
    if (!list) {
      list = document.createElement("div");
      list.className = "dz-preview-container mt-3 w-100";
      list.setAttribute("role", "list");
      zone.appendChild(list);
    }

    var error = zone.querySelector(".dz-error-message");
    if (!error) {
      error = document.createElement("div");
      error.className = "dz-error-message text-danger small mt-2";
      error.setAttribute("role", "alert");
      error.setAttribute("aria-live", "polite");
      zone.appendChild(error);
    }

    var files = [];
    // Original input index for each current row position. The combine_pdf
    // backend expects file_order to be a permutation of the original
    // input indices, so reorders must keep each file's original index.
    var order = [];

    function reportError(message) {
      error.textContent = message || "";
      if (message) zone.classList.add("has-error");
      else zone.classList.remove("has-error");
    }

    function commit() {
      var ok = syncInput(input, files);
      if (!ok && files.length) {
        reportError(t('browserCouldNotAttach', 'Your browser could not attach the selected files. Please re-select them.'));
      }
      list.textContent = "";
      files.forEach(function (file, index) {
        list.appendChild(buildFileRow(file, index, files.length, removeAt, move));
      });
      if (label) label.style.display = files.length ? "none" : "";
      var orderInput = document.getElementById("file-order-input");
      if (orderInput) {
        // Backend (combine_pdf) expects comma-separated original indices so
        // drag/reorder buttons actually control output page order.
        orderInput.value = order.join(",");
      }
      // Notify form-level listeners (e.g. the live workflow stepper) that the
      // file selection changed, since input.files is updated programmatically.
      input.dispatchEvent(new Event("input", { bubbles: true }));
    }

    function removeAt(index) {
      files.splice(index, 1);
      order.splice(index, 1);
      reportError("");
      commit();
    }

    function move(index, delta) {
      var next = index + delta;
      if (next < 0 || next >= files.length) return;
      var tmp = files[index];
      files[index] = files[next];
      files[next] = tmp;
      var t = order[index];
      order[index] = order[next];
      order[next] = t;
      commit();
    }

    function acceptFiles(incoming) {
      reportError("");
      var incomingArr = Array.prototype.slice.call(incoming || []);
      if (!multiple) incomingArr = incomingArr.slice(0, 1);
      if (!incomingArr.length) return;

      var added = [];
      for (var i = 0; i < incomingArr.length; i += 1) {
        var file = incomingArr[i];
        if (!allowedByAccept(file, accept)) {
          reportError(fmt(t('fileNotAccepted', '"%(name)s" is not an accepted file type.'), {name: file.name}));
          return;
        }
        if (maxSize && file.size > maxSize) {
          reportError(fmt(t('fileTooLarge', '"%(name)s" is %(size)s. The limit is %(limit)s.'), {name: file.name, size: humanSize(file.size), limit: humanSize(maxSize)}));
          return;
        }
        added.push(file);
      }
      for (var i = 0; i < added.length; i++) {
        files.push(added[i]);
        order.push(files.length - 1);
      }
      commit();
    }

    // Click / keyboard
    zone.setAttribute("tabindex", "0");
    zone.setAttribute("role", "button");
    if (!zone.getAttribute("aria-label")) {
      zone.setAttribute("aria-label", t(multiple ? 'chooseFiles' : 'chooseFile', multiple ? 'Choose files' : 'Choose a file'));
    }
    zone.addEventListener("click", function (e) {
      if (e.target.closest("button")) return;
      input.click();
    });
    zone.addEventListener("keydown", function (e) {
      if (e.key === "Enter" || e.key === " " || e.key === "Spacebar") {
        if (e.target.closest("button")) return;
        e.preventDefault();
        input.click();
      }
    });

    ["dragenter", "dragover"].forEach(function (evt) {
      zone.addEventListener(evt, function (e) {
        e.preventDefault();
        e.stopPropagation();
        zone.classList.add("drag-over");
      });
    });
    ["dragleave", "drop"].forEach(function (evt) {
      zone.addEventListener(evt, function (e) {
        e.preventDefault();
        e.stopPropagation();
        zone.classList.remove("drag-over");
      });
    });
    zone.addEventListener("drop", function (e) {
      if (e.dataTransfer && e.dataTransfer.files.length) acceptFiles(e.dataTransfer.files);
    });

    input.addEventListener("change", function () {
      acceptFiles(input.files);
    });

    // Submit state is handled centrally by workflow.js (it covers both the
    // top quick-run button and the bottom primary button). Keeping a second
    // handler here caused the button to stay disabled when validation failed.
    commit();
  }

  function init() {
    document.querySelectorAll('input[type="file"]').forEach(setup);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
