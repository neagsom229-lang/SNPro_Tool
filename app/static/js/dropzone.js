// Progressive enhancement for file inputs: wrap any
// <div class="upload-dropzone" data-for="inputId"> to support drag-and-drop,
// click-to-browse, type/size validation, file list with remove buttons,
// media previews via URL.createObjectURL, and keyboard operation.
(function () {
  function humanSize(bytes) {
    if (!bytes && bytes !== 0) return "";
    const units = ["B", "KB", "MB", "GB"];
    let i = 0;
    let n = bytes;
    while (n >= 1024 && i < units.length - 1) {
      n /= 1024;
      i += 1;
    }
    return `${n.toFixed(n >= 10 || i === 0 ? 0 : 1)} ${units[i]}`;
  }

  function setup(zone) {
    const inputId = zone.dataset.for;
    const input = document.getElementById(inputId);
    if (!input) return;

    const label = zone.querySelector(".dropzone-label") || zone.querySelector("p");

    let previewContainer = zone.querySelector(".dz-preview-container");
    if (!previewContainer) {
      previewContainer = document.createElement("div");
      previewContainer.className = "dz-preview-container mt-3";
      zone.appendChild(previewContainer);
    }

    let errorContainer = zone.querySelector(".dz-error-message");
    if (!errorContainer) {
      errorContainer = document.createElement("div");
      errorContainer.className = "dz-error-message text-danger small mt-2";
      errorContainer.setAttribute("role", "alert");
      errorContainer.setAttribute("aria-live", "polite");
      zone.appendChild(errorContainer);
    }

    function validateAndShow(files) {
      errorContainer.textContent = "";
      previewContainer.innerHTML = "";

      if (!files || files.length === 0) {
        if (label) label.style.display = "";
        return;
      }

      const file = files[0];
      const maxSize = parseInt(zone.dataset.maxSize || (500 * 1024 * 1024), 10);
      if (file.size > maxSize) {
        errorContainer.textContent = `File is too large (${humanSize(file.size)}). Max allowed is ${humanSize(maxSize)}.`;
        input.value = "";
        if (label) label.style.display = "";
        return;
      }

      const accept = input.getAttribute("accept");
      if (accept) {
        const allowedExts = accept.split(",").map(e => e.trim().toLowerCase());
        const fileName = file.name.toLowerCase();
        const matches = allowedExts.some(ext => {
          if (ext.startsWith(".")) {
            return fileName.endsWith(ext);
          }
          return file.type.match(new RegExp(ext.replace("*", ".*")));
        });
        if (!matches) {
          errorContainer.textContent = `Invalid file type. Allowed: ${accept}`;
          input.value = "";
          if (label) label.style.display = "";
          return;
        }
      }

      if (label) label.style.display = "none";

      const item = document.createElement("div");
      item.className = "d-flex align-items-center justify-content-between bg-body p-2 rounded border";

      const info = document.createElement("div");
      info.className = "d-flex align-items-center gap-2 text-start text-truncate";
      info.innerHTML = `<i class="bi bi-file-earmark-check text-success fs-5"></i><div class="text-truncate"><div class="fw-semibold small text-truncate">${file.name}</div><div class="text-secondary" style="font-size:0.75rem;">${humanSize(file.size)}</div></div>`;
      item.appendChild(info);

      const removeBtn = document.createElement("button");
      removeBtn.type = "button";
      removeBtn.className = "btn-close btn-sm";
      removeBtn.setAttribute("aria-label", "Remove file");
      removeBtn.addEventListener("click", (e) => {
        e.stopPropagation();
        input.value = "";
        previewContainer.innerHTML = "";
        errorContainer.textContent = "";
        if (label) label.style.display = "";
      });
      item.appendChild(removeBtn);
      previewContainer.appendChild(item);

      if (file.type.startsWith("image/")) {
        const img = document.createElement("img");
        img.src = URL.createObjectURL(file);
        img.className = "mt-2 rounded img-fluid";
        img.style.maxHeight = "120px";
        previewContainer.appendChild(img);
      } else if (file.type.startsWith("video/")) {
        const vid = document.createElement("video");
        vid.src = URL.createObjectURL(file);
        vid.className = "mt-2 rounded w-100";
        vid.style.maxHeight = "140px";
        vid.controls = true;
        previewContainer.appendChild(vid);
      } else if (file.type.startsWith("audio/")) {
        const aud = document.createElement("audio");
        aud.src = URL.createObjectURL(file);
        aud.className = "mt-2 w-100";
        aud.controls = true;
        previewContainer.appendChild(aud);
      }
    }

    zone.addEventListener("click", (e) => {
      if (e.target.closest("button")) return;
      input.click();
    });
    zone.setAttribute("tabindex", "0");
    zone.addEventListener("keydown", (e) => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        input.click();
      }
    });

    ["dragenter", "dragover"].forEach((evt) =>
      zone.addEventListener(evt, (e) => {
        e.preventDefault();
        zone.classList.add("drag-over");
      })
    );
    ["dragleave", "drop"].forEach((evt) =>
      zone.addEventListener(evt, (e) => {
        e.preventDefault();
        zone.classList.remove("drag-over");
      })
    );
    zone.addEventListener("drop", (e) => {
      const dropped = e.dataTransfer.files;
      if (dropped && dropped.length) {
        input.files = dropped;
        validateAndShow(dropped);
      }
    });

    input.addEventListener("change", () => {
      validateAndShow(input.files);
    });

    const form = zone.closest("form");
    if (form && !form.dataset.submittingBound) {
      form.dataset.submittingBound = "true";
      form.addEventListener("submit", () => {
        const btn = form.querySelector('button[type="submit"]');
        if (btn && !btn.disabled) {
          btn.disabled = true;
          btn.setAttribute("aria-busy", "true");
          btn.innerHTML = '<span class="spinner-border spinner-border-sm me-2" role="status" aria-hidden="true"></span>Processing…';
        }
      });
    }
  }

  document.addEventListener("DOMContentLoaded", () => {
    document.querySelectorAll(".upload-dropzone[data-for]").forEach(setup);
  });
})();
