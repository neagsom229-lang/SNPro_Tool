/* SNPro on-device AI assist.
 *
 * Uses the browser's built-in Language Model API (Chrome's Gemini Nano via
 * `LanguageModel`, or the older `ai.languageModel`). That means:
 *   - no API key and no server cost,
 *   - the text never leaves the device (fits SNPro's privacy promise),
 *   - nothing is downloaded or initialized until the user clicks.
 *
 * Progressive enhancement: if the browser has no built-in model, no UI is
 * added at all. Fields opt in with data-ai-assist="clean,speak,...".
 */
(function () {
  "use strict";

  var ACTIONS = {
    clean: {
      label: ((window.SNPRO_I18N||{}).cleanUp||"Clean up"),
      icon: "bi-magic",
      instruction: "Fix grammar, punctuation and casing in the text below. Keep the meaning, language and formatting. Return only the corrected text, with no commentary."
    },
    shorten: {
      label: ((window.SNPRO_I18N||{}).shorten||"Shorten"),
      icon: "bi-scissors",
      instruction: "Shorten the text below by about half while keeping every important fact. Return only the shortened text, with no commentary."
    },
    speak: {
      label: ((window.SNPRO_I18N||{}).makeSpeakable||"Make it speakable"),
      icon: "bi-mic",
      instruction: "Rewrite the text below to sound natural when read aloud: short sentences, no markdown, no emoji, no abbreviations that are hard to pronounce. Keep the language. Return only the rewritten text."
    },
    title: {
      label: ((window.SNPRO_I18N||{}).suggestTitle||"Suggest a title"),
      icon: "bi-type-h1",
      instruction: "Write one short, specific title (max 8 words) for the content below. Return only the title, with no quotes and no commentary."
    }
  };

  var MAX_CHARS = 6000;

  function getApi() {
    if (window.LanguageModel && typeof window.LanguageModel.create === "function") {
      return {
        availability: function () {
          return window.LanguageModel.availability
            ? window.LanguageModel.availability()
            : Promise.resolve("available");
        },
        create: function (opts) { return window.LanguageModel.create(opts); }
      };
    }
    if (window.ai && window.ai.languageModel) {
      var lm = window.ai.languageModel;
      return {
        availability: function () {
          if (!lm.capabilities) return Promise.resolve("available");
          return lm.capabilities().then(function (c) { return c.available === "no" ? "unavailable" : "available"; });
        },
        create: function (opts) { return lm.create(opts); }
      };
    }
    return null;
  }

  var api = getApi();
  var fields = Array.prototype.slice.call(document.querySelectorAll("[data-ai-assist]"));
  if (!api) return;

  var sessionPromise = null;
  var sessionProgress = 0;
  var progressListeners = [];
  var availabilityValue = "unknown";

  function reportProgress(pct) {
    sessionProgress = pct;
    progressListeners.slice().forEach(function (fn) {
      try { fn(pct); } catch (e) { /* listener errors must not break the run */ }
    });
  }

  function getSession(onProgress) {
    if (onProgress) {
      progressListeners.push(onProgress);
      if (sessionProgress > 0) onProgress(sessionProgress);
    }
    if (!sessionPromise) {
      sessionProgress = 0;
      // `monitor` is how Chrome reports a one-time model download. On an
      // already-installed model no progress events fire and this is a no-op.
      var options = {
        monitor: function (monitor) {
          if (!monitor || typeof monitor.addEventListener !== "function") return;
          monitor.addEventListener("downloadprogress", function (e) {
            if (e && e.total > 0) {
              reportProgress(Math.min(100, Math.round((e.loaded / e.total) * 100)));
            }
          });
        }
      };
      sessionPromise = Promise.resolve(api.create(options))
        .then(function (session) {
          progressListeners = [];
          return session;
        })
        .catch(function (err) {
          progressListeners = [];
          sessionProgress = 0;
          sessionPromise = null;
          throw err;
        });
    }
    return sessionPromise;
  }

  function buildToolbar(field) {
    var keys = (field.getAttribute("data-ai-assist") || "").split(",")
      .map(function (k) { return k.trim(); })
      .filter(function (k) { return ACTIONS[k]; });
    if (!keys.length) return;

    var bar = document.createElement("div");
    bar.className = "ai-assist";
    bar.setAttribute("data-ai-for", field.id || "");

    var label = document.createElement("span");
    label.className = "ai-assist-label";
    label.title = (window.SNPRO_I18N||{}).runsInBrowser||"Runs in your browser. Your text never leaves your device.";
    label.innerHTML = '<i class="bi bi-stars" aria-hidden="true"></i> ' + ((window.SNPRO_I18N||{}).onDeviceAI||'On-device AI');
    bar.appendChild(label);

    var status = document.createElement("span");
    status.className = "ai-assist-status";
    status.setAttribute("role", "status");
    status.setAttribute("aria-live", "polite");

    var buttons = [];

    var undo = document.createElement("button");
    undo.type = "button";
    undo.className = "btn btn-sm btn-outline-snpro ai-assist-undo";
    undo.innerHTML = '<i class="bi bi-arrow-counterclockwise" aria-hidden="true"></i> Undo';
    undo.hidden = true;
    undo.addEventListener("click", function () {
      if (field.dataset.aiPrevious === undefined) return;
      field.value = field.dataset.aiPrevious;
      delete field.dataset.aiPrevious;
      field.dispatchEvent(new Event("input", { bubbles: true }));
      undo.hidden = true;
      status.textContent = (window.SNPRO_I18N||{}).reverted||"Reverted.";
      field.focus();
    });

    function setBusy(busy, activeBtn) {
      buttons.forEach(function (b) {
        b.disabled = busy;
        if (b === activeBtn) b.setAttribute("aria-busy", busy ? "true" : "false");
      });
    }

    keys.forEach(function (key) {
      var action = ACTIONS[key];
      var btn = document.createElement("button");
      btn.type = "button";
      btn.className = "btn btn-sm btn-outline-snpro ai-assist-btn";
      btn.innerHTML = '<i class="bi ' + action.icon + '" aria-hidden="true"></i> ' + action.label;
      btn.addEventListener("click", function () {
        var original = field.value;
        if (!original.trim()) {
          status.textContent = (window.SNPRO_I18N||{}).addSomeText||"Add some text first.";
          field.focus();
          return;
        }
        if (original.length > MAX_CHARS) {
          status.textContent = ((window.SNPRO_I18N||{}).textTooLong||'Text is too long for on-device AI (max %(max)s characters).').replace('%(max)s', MAX_CHARS);
          return;
        }
        setBusy(true, btn);
        status.textContent = availabilityValue === "available" ? "Working on-device…" : "Preparing on-device model…";
        getSession(function (pct) {
          status.textContent = "Preparing on-device model… " + pct + "%";
        })
          .then(function (session) {
            status.textContent = "Working on-device…";
            return session.prompt(action.instruction + "\n\nText:\n" + original);
          })
          .then(function (result) {
            var text = (result || "").trim();
            if (!text) throw new Error("empty result");
            field.dataset.aiPrevious = original;
            field.value = text;
            field.dispatchEvent(new Event("input", { bubbles: true }));
            undo.hidden = false;
            status.textContent = "Done · on your device";
          })
          .catch(function () {
            status.textContent = (window.SNPRO_I18N||{}).onDeviceUnavailable||"On-device AI is unavailable right now.";
          })
          .then(function () {
            setBusy(false, btn);
          });
      });
      buttons.push(btn);
      bar.appendChild(btn);
    });

    bar.appendChild(undo);
    bar.appendChild(status);
    field.insertAdjacentElement("afterend", bar);
  }

  var availabilityPromise = api.availability()
    .then(function (availability) {
      availabilityValue = availability;
      return (availability === "unavailable" || availability === "no") ? "no" : "yes";
    })
    .catch(function () { return "no"; });

  // Enhance one field. Safe to call again for fields created later (e.g. the
  // transcript preview on the job page); marks the field so it runs once.
  function enhance(field) {
    if (!field || field.dataset.aiEnhanced === "1") return;
    availabilityPromise.then(function (state) {
      if (state !== "yes" || field.dataset.aiEnhanced === "1") return;
      field.dataset.aiEnhanced = "1";
      buildToolbar(field);
    });
  }

  fields.forEach(enhance);
  window.SNProAiAssist = { enhance: enhance };

  window.addEventListener("pagehide", function () {
    if (!sessionPromise) return;
    sessionPromise.then(function (session) {
      if (session && typeof session.destroy === "function") session.destroy();
    }).catch(function () {});
    sessionPromise = null;
  });
})();
