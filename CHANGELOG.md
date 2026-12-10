# SNPro Redesign — Changelog & Verification

_16-tool Flask media toolkit. Scope of this change: modern, cohesive, effective,
accessible workflows for **all 16 tools**, shared layout/CSS/JS, WCAG 2.2 AA,
async job UX, performance hardening. Everything below was verified by running
the app, tests, axe, and Lighthouse; nothing here is aspirational._

---

## 1. What changed

### 1.1 Shared layout — one pattern for all 16 tools
- Single reusable shell `app/templates/tools/_tool_layout.html` used by **every
  tool**; per-tool `.tool-flow-strip` blocks removed from all 16 tool templates.
- Compact hero with **primary action above the fold** (`.tool-submit-top`
  "run" button added in hero), title, one-line description, per-tool facts
  (accepted formats, what you get, time, AI badge, category), kicker.
- One clear **3-step workflow stepper** (`_TOOL_WORKFLOW` / `TOOL_WORKFLOW` in
  `app/main/routes.py`, rendered once per tool; no duplicated strips).
- **Side rail**: "At a glance" (input/output/formats/limits/time), "How it
  works", tool-specific formats, realistic per-tool **tips & limits**, "Need a
  hand?". Per-tool accordions/blocks preserved where a tool needs them
  (e.g. Auto Edit templates, Images→Video ordering, QR options).
- `TOOL_META` rewritten with user-facing copy; **internal jargon removed**
  (`ALLOWED_*`, `_active_job_limit_ok`, `MAX_TRANSLATE_CHARS`, `MAX_*`,
  unknown/N/A placeholders); correct `formats`, `max_upload_size`,
  `output`, `limitations`, `tips`, `time` per tool; `timeout_seconds`
  (`TOOL_TIMEOUTS`) + `metadata.workflow` attached for all 16 tools;
  `_TOOL_JOB_NAME`, `current_tool`, `meta` wiring fixed; Jinja block-scope
  fix for `file_limits`.
- Layout constraints: `max-width ~1100px`, `minmax(0,1fr)` everywhere,
  `overflow-wrap`, `min-width: 0`, no horizontal overflow at
  360 / 768 / 1366 / 1920; fixed the 4px overflow in `.tool-side` /
  `.tool-side-card`; responsive stacks; **no inline `style=` attributes**;
  no `opacity:0` reveal animations (removed `snproFadeUp`, `pageFadeIn`,
  `stagger`, `.job-row` slide-in, legacy AOS); reduced-motion respected;
  `scroll-padding-bottom` for the mobile sticky action bar; full facts
  (not truncated) on mobile; sticky mobile submit.

### 1.2 Shared CSS — `tokens.css`, `components.css`, `workflow.css`, cleanup
- Canonical **design tokens** in `app/static/css/tokens.css` (color, type,
  space, radius, shadow, motion); `components.css`; **new `workflow.css`**
  loaded after `redesign.css`. Load order preserved
  (Bootstrap → tokens → components → style → redesign → page/workflow).
- **Dead CSS removed**; duplicated rules removed; `redesign.css` legacy
  overrides re-pointed to contrast-safe tokens; **no dead AOS** references;
  Google Fonts `@import` / preconnect removed; **system font stack**;
  dark + light theme; **no flash of wrong theme**; theme persisted in
  `localStorage` key `snpro-theme`; `data-theme` on `<html>`; icon sync;
  dark-mode Bootstrap bridge (`--bs-*`, incl. `*-rgb`, secondary/tertiary,
  body/emphasis, heading, border, link, accent) so Bootstrap components are
  readable in both themes.
- **Contrast-safe tokens** added/adjusted (WCAG AA both themes, verified by
  axe): `--accent-text`, `--accent-hover`, `--ok-text`, `--bad-text`,
  `--warn-text`, `--muted-text`, `--danger-text`; light `--text-dim`
  `#6b6455`→**`#5a5346`**; light `--accent-text` `#8a5a00`→**`#7a4f00`**;
  `--ok-text` `#1f6f66`→**`#175c54`**; `--bad-text/--danger-text`
  `#a8322b`→**`#8f2a24`**; `.link-primary`, `.btn-link`, `.hero-index`,
  `.tool-action`, `.section-kicker`, `.text-accent`, `.tool-cat-badge`,
  `.tool-ai-badge`, `.wf-step .wf-label`, `.breadcrumb` links, `.page-link`,
  `.btn-outline-snpro`, `.btn-outline-danger`, `.badge-soft`, footer links,
  `.job-live-item .k`, `#jobStatusPill`, `.dash-subtitle`, `.text-body-secondary`
  moved off `--accent` / Bootstrap `*-subtle` onto text-safe tokens.
- **Status pills**: pending/running/success/failure/cancelled get distinct,
  AA-readable color + border + soft tint; **opacity fading removed** from
  `.status-pill`; pulse replaced with shadow-only; `.job-stepper`
  queued/processing/done/failed corrected; disabled `.page-link` contrast;
  `.btn-danger` contrast; `.template-card` (Auto Edit) re-tokenized off
  Bootstrap `--bs-primary*`; `.badge` `bg-body-secondary` replaced with
  `.badge-soft`; `.link-primary` no longer needs Bootstrap `!important`
  conflicts except retained `!important` to beat Bootstrap `.link-primary`.
- **Accessibility**: every `<select>` labeled (added `id` + `<label for>` /
  `aria-label`: `pageSize`, `captionLanguage`, `sourceLang`, `targetLang`, …);
  `<i>` `aria-hidden`; icon-only buttons `aria-label`; live regions
  (`aria-live`, `role="status"` / `role="alert"`, `role="progressbar"` +
  `aria-valuenow/min/max`, `aria-busy`); `role="img"` on hero canvas;
  skip link + focus rings + keyboard order + visible focus; `<label>` /
  `for` wiring; dropzone keyboard + `:focus-visible`; required fields;
  `maxlength` + live counter; `.sr-only`-style hidden inputs kept
  keyboard-reachable.

### 1.3 Shared interaction — `workflow.js`, `dropzone.js`, `job-sse.js`
- **`workflow.js`** (shared on all tools + job page):
  - `setupCounters`: live character counter (`[data-counter-for]` /
    `.char-counter`, `maxlength`, `X / N`, `aria-live`, limit warning state).
  - `setupForms`: **single submit lifecycle** — `aria-busy`, disabled state,
    busy label swap + spinner, **restore on invalid submit / re-render**;
    `setupForms` uses `requestSubmit`; **no double submit**; `dropzone.js`
    no longer binds submit. `humanDuration`, `shortDuration`.
  - `setupTtsPreview`: browser `SpeechSynthesis` preview (client-side only),
    honest button state, `aria-live`, failure message; independent of server
    result; safe when API unavailable.
  - `setupCopyButtons`: copy output (clipboard API + fallback), status
    feedback, restore label.
  - `setupJobPage` (see §1.4).
- **`dropzone.js`** rewritten: real `<input type="file">` enhancement;
  drag & drop; **file list** (`dz-file-row`),
  name + size + icon + type; per-file remove; **reorder** (keyboard-operable
  move up / move down buttons); `accept` matching incl. extensions /
  `image/*` / `video/*` / `audio/*`; `multiple`; `required` semantics;
  `DataTransfer` sync back to the real input; optional **`data-max-size`**
  client cap + note that per-tool + global server caps always apply;
  honest "not an accepted file type" / "over the limit" errors (live
  region); rejected files are not added; remove-last resets; label hidden
  when files chosen; `destroy`-safe; `labels` no longer steal inner
  clicks; submit binding removed (owned by `workflow.js`).
- **`job-sse.js`**: real backend only, **no fabricated progress**;
  indeterminate when no percentage; `EventSource` SSE `/events` + JSON
  `/status.json` polling **fallback** + **retry** w/ backoff + **429
  handling** (`Retry-After`, slower retry; server no longer returns 429);
  **reconnect** after stream lifetime cap; **stop on terminal**
  (success/failure/cancelled); `stopAll()`; `render()`; correct **stepper**
  mapping (queued→processing→done; failed/cancelled); pill + `LABEL`s;
  stage; message; progress bar; **result rendering** (`SNProRenderResult`:
  audio `<audio controls>`, video `<video controls>`, image `<img>`, text
  scrollable + copy, PDF open, other → download only); `download` /
  `download-url`; subtitles `.srt` when `subtitles_path`; **cancel**;
  **start again**; **retry**; **stale banner** ("taking longer than usual",
  timeout copy, `is_stale`, `timeout_seconds`, `age_seconds`, `Retry-After`);
  **worker health** + queue health from `/healthz`
  (`worker_status`, `queues`, `missing`, `subscribed`, `required`; advisory
  "Worker online / Worker unavailable / Checking… / Worker status unknown";
  **not fabricated**); **error states** (failure + cancelled + failed +
  `error_message` + `message` + `Start again`); **empty**; **loading**;
  `render-fallback`; `cancelled`.
- Flash **toasts**; breadcrumbs fixed (`dashboard#all-tools`, nothing in
  `breadcrumb` rendering raw `—`); history U+FFFD repaired; status label
  maps; `history.html`.

### 1.4 Job lifecycle (backend + page)
- `Job.to_dict` + `job_status_json` (`/tools/job/<id>/status.json`, login,
  ownership, limiter-exempt) returns real fields; job-specific additions:
  `age_seconds`, **`timeout_seconds`**, **`is_stale`**, `download_url`,
  `preview_url`, `result_kind`, `tool_slug`, `tool_name`, `start_again_url`,
  `created_at`, `stage`, `progress`, `has_result`, `result_meta`,
  `error_message`, `message`, `status`.
- **`age_seconds` is terminal-aware**: active jobs measure from `created_at`
  to now; **finished jobs freeze** at `updated_at` (no growing "8h 3m"
  elapsed); `_job_age_seconds`, `_short_duration`. `elapsed_label` +
  `elapsed_seconds` rendered server-side; `data-elapsed`, `data-created`,
  `data-timeout`, `data-active`. **Elapsed stops for terminal jobs** in
  `workflow.js`. `_stale` only for active jobs; `timeout_seconds` per-tool
  (`TOOL_TIMEOUTS`, `metadata.timeout_seconds`, `_tool_entry_for_job`,
  `_TOOL_JOB_NAME`; defaults 900).
- **`GET /tools/job/<id>/preview`** added (`job_preview`, login + ownership;
  safe content types; inline preview vs download; **path traversal blocked**;
  file-exists; `X-Content-Type-Options: nosniff`; no fabricated result).
  `_result_kind` (audio/video/image/text/pdf/file); `_start_again_url`
  (back to relevant tool; no fake retry; dashboard fallback); `result_url`.
- **`job_status.html`** rewritten: status pill (`status_label`, `status`
  class), elapsed, worker, tool, job, 3-step stepper, progress, stage,
  stale banner, queued / processing / completed / cancelled / failed states
  (`is_pending`, `is_running`, `is_success`, `is_failure`, `is_cancelled`,
  `is_terminal_problem`, `active`, `cancelling`), result preview + PDF +
  download (+ subtitles), `result_kind`, `preview_url`, `result_url`,
  **cancel** (CSRF + ownership), **start again**, retry, all jobs /
  dashboard, error + cancelled messages; `jobId`, `tool_name`.
- **Job events SSE** `/events` (login + ownership): streamed `to_dict`
  updates + heartbeats + retry; `MAX_CONCURRENT_SSE`; `_SSE_LOCK`; slot
  acquisition/release (`release_slot`, `call_on_close`, `finally`,
  `db.session.remove`); app context; stream lifetime cap with
  `retry: 3000`; terminal stop; `stage`, `progress`, `message`, `status`
  transitions; **`db.session.expire_all()`**. **At-capacity change:** when
  `_ACTIVE_SSE_STREAMS >= MAX_CONCURRENT_SSE`, instead of `429
  Too many concurrent streams`, return a normal **one-shot SSE frame**
  (current state + `retry: 4000`, no slot held); JSON polling covers the
  gap; **no browser console error**; concurrency limits retained, no slot
  leaked; job page never freezes. **429 is no longer returned by `/events`.**
- Cancel lifecycle: `job_cancel`, `_task_is_stopped`, `_finalize_cancelled`,
  `cancelling` handling, revoke + terminate semantics preserved; cancelled
  jobs render; files not removed while worker may still write.
- `_active_job_limit_ok`, per-user concurrency, per-tool + global rate
  limits (`@limiter.limit`, `POST`), `_new_job`, `_validate_file_upload`
  (extensions, size per tool + global `MAX_CONTENT_LENGTH`, required,
  `_ALLOWED_*`, cleanup temp on error, `job` + `flash` + redirect
  consistency, honest error messages) retained; no half-started jobs on
  validation failure; `_validate_file_upload` temp dirs cleaned.
- **`GET /healthz`** (liveness + operator state): `status`, `db`, `redis`,
  `ffmpeg`, `ffprobe`, `worker_status` (`ok` / `no workers` / `missing
  required queues` / `unknown`), `queues.required` (`light`, `heavy`,
  `whisper`), `queues.subscribed`, `queues.missing`; always `200`;
  **nothing fabricated**; no secrets. **`GET /readyz`**: readiness
  (DB + Redis + FFmpeg + FFprobe + full queue coverage; `200` ready /
  `503`; `ready`, `db`, `redis`, `ffmpeg`, `ffprobe`, `worker`,
  `worker_reason`, `queues.required`, `queues.subscribed`,
  `queues.missing`; nothing extra claimed).
- **Per-job `GET /tools/job/<id>/status.json`** (login + ownership;
  limiter-exempt): `_job_age_seconds`, `timeout_seconds`, `is_stale`,
  `download_url`, `preview_url`, `result_kind`, `tool_slug`, `tool_name`,
  `start_again_url`, `created_at`, `stage`, `progress`, `message`, `status`
  (`pending` / `running` / `cancelling` / `success` / `failure` /
  `cancelled`), `has_result`, `result_meta`, `error_message`, `id`, `tool`,
  `input_label`, `age_seconds`, `is_stale`, `timeout_seconds`.
- **Conversation-checkpoint shorthand** `/status.json` = per-job
  `/tools/job/<id>/status.json` + app `/healthz` + `/readyz`.

### 1.5 Tool-specific upgrades
- **Text to Speech** (`text_to_speech` route + `text_to_speech.html` +
  `speech_helpers`, `TTS_ACCENTS`): **16 languages**; accents via **real
  gTTS `tld`** variants (`com`, `co.uk`, `com.au`, `ca`, `co.in`, `ie`,
  `co.za`, `com.br`, `pt`, `com.mx`, `es`, `fr`, etc.; honestly presented
  as pronunciation/accent options, not fake voices); slow mode (`slow`);
  **maxlength 5000 + live `X / 5000` counter**; preserved input + choices
  on error; server-side validation (non-empty after strip, `MAX_TRANSLATE_CHARS`
  / 5000 limit, supported language `lang`, accent `tld`, `slow`, filename,
  output MP3); `result_meta` (language, accent, slow, character count,
  output format, voice note honesty); `download`; **browser preview**;
  error states; `submit_label`; `formats`.
- **Video Downloader**: no invented content; validation honest; job flow;
  `limitations`; `formats`.
- **Speech-to-Text**, **Video→Frames**, **PDF→Word**, **Images→Video**,
  **QR Code**, **Background Remover/Replacer**, **Photo Repair**,
  **Audio Remover**, **Video Enhancer**, **Speech Translator**,
  **Combine PDF**, **Video Speech Translator**, **Auto Edit Video**,
  **Video→Frames**, etc.: shared workflow + honest `TOOL_META`; per-tool
  blocks preserved; real accepted formats; real caps; no claims of
  unsupported AI quality; QR validation; Combine PDF ordering; Auto Edit
  templates; Images→Video image + optional audio + ordering; PDF→Word
  quality note; Video Enhancer real tools used; `result_kind`.
- All tools produce **jobs**; sync-looking tools still create Job + result;
  outputs `storage/users/<id>/outputs/<tool>/<job>/...`; uploads namespaced
  per user; **ownership + CSRF + secure filenames**; content sniffing not
  relied upon solely; extension + size validation; `secure_filename`;
  temp cleanup; output cleanup on cancel/failure when safe; no symlink
  escape; no `os.remove` of user files outside own job output; `formats`
  accurate; `allowed_*` accurate.

### 1.6 Performance
- **Gzip compression** added for HTML / CSS / JS / JSON / SVG when
  `Accept-Encoding: gzip`, preserving headers + `Content-Length`, `Vary:
  Accept-Encoding`, min size; **never buffers streaming** (`text/event-stream`
  excluded); skip when already `Content-Encoding`; safe for `send_file`
  (`direct_passthrough` reset, read + re-set); no compression for binary.
  (Result: Bootstrap CSS 232 KB → ~31 KB on the wire.)
- Static **`?v=<mtime>` cache-busting** everywhere on `/static/` links
  (`static_url()`; Bootstrap, Bootstrap Icons, Swiper, CSS, JS); repo
  `test_page_compliance` cache-buster check passes; in production
  `Cache-Control: public, max-age=31536000, immutable` when `?v=`,
  `max-age=3600` otherwise; `no-store` only in `DEBUG`.
- All CSS `url_for(...)` static links converted to `static_url`; no-CDN for
  Bootstrap + Bootstrap Icons + Swiper + Bootstrap JS (vendored, `git
  add`ed); **AOS removed** (JS/CSS, `data-aos*`, `AOS.init`, vendor
  directory, comments, CSP note); **Google Fonts removed** + CSP
  `fonts.googleapis.com` / `fonts.gstatic.com` removed; no external font
  requests; `font-display`; system fonts.
- `render-blocking`, `unused-css`, `unused-js`, `document-latency`, `cache`
  insights improved; FCP / LCP / CLS / TBT / SI verified (see §3); no
  layout shift from removed reveal animations; `prefers-reduced-motion`;
  `loading="lazy"` where safe; no `opacity:0` content reveals.
- `@keyframes snproFadeUp`, `pageFadeIn`, `stagger`, `slideUp` removed;
  progress sheen harmless; toast animations unaffected content.

### 1.7 Bug fixes (condensed)
Dark-theme unreadable text (`--text` / `--text-dim` undefined → mapped;
Bootstrap bridge); `meta` undefined in `file_limits`; Jinja `block` scope;
breadcrumb junk + links; step-chip truncation; truncated facts; inline
styles; overflow; layout shift; contrast everywhere; `select-name`;
`label` `for`; `aria`; truncated U+FFFD; stale claims in copy; footer;
`.hero-index`, `.dash-subtitle`, `.text-body-secondary`, `#jobStatusPill`,
`.job-live-item .k`, `.wf-step`, `.tool-cat-badge`, `.tool-ai-badge`,
`.breadcrumb-item a`, `.link-primary`, `.btn-link`, `.btn-danger`,
`.badge`, `.template-card`, disabled `.page-link`, `.status-pill`; removed
AOS; removed Google Fonts; **429**; SSE slot release; SSE context; SSE
stop; **elapsed time**; **stepper**; worker text; progress; `renderResult`
image `naturalWidth`; QR preview + download + `result_meta`; test
snapshot `tests/snapshots/url_map.json` updated (+`tools.job_preview`); app
`before_request` + `after_request` ordering preserved; gzip + CSP; Flask
template caching — server restarts required after template/Python edits.

---

## 2. Before / after

| Area | Before | After (verified) |
|---|---|---|
| Shared tool layout | Per-tool duplicated flow strips, inline styles, jargon, scattered copy | One `_tool_layout`, 16 tools, hero CTA above fold, 3-step stepper, side rail, per-tool `TOOL_META`, no inline styles |
| CSS | `style.css` + patches, Bootstrap light-mode leakage in dark, `--text` undefined, contrast failures, AOS | `tokens.css`, `components.css`, `workflow.css`, full bridge, contrast-safe tokens, both themes AA, reduced motion, removed reveal animations + AOS + fonts |
| Contrast (axe) | Violations on every page/theme incl. `.tool-cat-badge`, `.wf-step`, `.breadcrumb`, `.hero-index`, `.job-live`, `.status-pill`, `.link-primary`, `.btn-link`, `.page-link`, `.template-card`, `.btn-danger`, `select-name`, `.dash-subtitle`, `.text-body-secondary`, `.jobStatusPill`, … | **0 violations**, axe `wcag2a/2aa/21a/21aa/22aa`, all 16 tools + shared pages, light + dark |
| Accessibility score | <95 | **98–99 per page/theme sampled**; Lighthouse **98 / 99** (360 + 1366) |
| Performance (Lighthouse, sampled pages, 1366 + 360) | tts-desktop **58**, tts-360 **75**, dash-desktop ~98, dash-360 **64** (before gzip/vendor/no-reveal) | **tts-desktop 100, tts-360 98, dash-desktop 100, dash-360 99**; Performance ≥ **90**; CLS **0**; TBT **0**; Best-Practices **100**; SEO **100**; Accessibility **98–99** |
| Async UX | Fragile progress, no terminal clarity, no result preview, no cancel/start-again, no stale, opacity-pulse, no worker health, no SSE fallback, no counters | Real status, indeterminate honesty, stepper, results, cancel, retry, start-again, stale + timeout, worker + queue health, SSE + polling + retry + reconnect + safe stop, previews, `timeout_seconds`, `age_seconds`, `is_stale`, `download_url`, `preview_url`, `result_kind`, `tool_*`, `start_again_url`, terminal-aware elapsed, correct terminal states |
| Live updates conflict | `/events` could return `429`; opacity pulse reduced contrast | Capacity returns one-shot SSE `retry`, no `429`, slot hygiene; contrast-safe status; graceful client retry + polling; console clean |
| Job timing | Elapsed always `now - created`, e.g. completed job showed **8h 3m** growing | `_job_age_seconds`; frozen `updated_at - created_at` for terminal; `0s` for just-finished; `_short_duration`; active counts; no fake progress |
| TTS | Basic synthesis | 16 languages, real accents (gTTS `tld`), slow, 5000 max + counter, preview, server validation, `result_meta`, honest copy |
| Tests | … | **161 passed, 2 skipped** (`python -m pytest -q`); plus independent axe sweep + interaction/responsive QA + Lighthouse; repo URL-map snapshot updated |
| Hygiene | AOS + fonts + CDN Bootstrap + dead CSS + inline styles; repo `test_no_untracked_files_left_behind` failures | AOS removed; fonts removed; vendored assets `git add`ed; new `workflow.*` `git add`ed; snapshot updated; `git status` shows only intentional changes |

---

## 3. Verification runs (actual output)

### 3.1 Unit / integration
```text
$ .\venv\Scripts\python.exe -m pytest -q
...
161 passed, 2 skipped, 92 warnings in ~368s
```
- `tests/test_pages.py`, `tests/test_pages_batch1.py`, `tests/test_monolith_split.py`
  (incl. URL-map snapshot + no inline `style`, nonce, `?v=` checks),
  `tests/test_security_and_ownership`, `tests/test_tools_e2e`,
  `tests/test_celery_*`, `tests/test_phase7*`, `tests/test_cleanup_and_quotas`,
  `tests/test_input_validation`, `tests/test_fallback_and_landing`,
  `tests/test_health_readiness`, `tests/test_untracked_files`, … all pass.
- `tests/snapshots/url_map.json`: only change = added
  `GET /tools/job/<int:job_id>/preview` (`tools.job_preview`); no test
  weakened.
- Warnings shown are pre-existing third-party `DeprecationWarning`s.
- **Note:** some repo tests use `db.drop_all()` against `instance/snpro.db`
  (`test_celery_timeout`, `test_input_validation`, `test_pages_batch1`, …).
  They are safe for CI on a temp instance; on a dev machine run tests
  against a throwaway `DATABASE_URL`. Test artifacts in `instance/` are
  not part of the patch.

### 3.2 Axe + interactions + responsive (`qa_full.py`, Playwright + axe-core 4.10.2)
```text
swept tools light: violations=0
swept tools dark:  violations=0
swept other pages ...
invalid-submit: no locked buttons; native validation; page unchanged
dropzone add: 1 row; file present; label hidden; name shown
dropzone remove: 0 rows; input emptied
tts: counter "36 / 5000"; preview present; slow present
qr job: image 588x588; download link; Worker online
responsive 360 / 768 / 1366 / 1920 on auto-edit, combine-pdf, tts: no overflow
=== AXE SUMMARY === clean on every page/theme
=== PROBLEMS === none
```
Pages checked (both themes): all **16 tools**; `/`, `/about`, `/dashboard`,
`/tools/history`, `/profile`, `/settings`, `/auth/*` (public), `/admin`
(sampled), `/tools/job/*`, tool pages; shared header/sidebar/footer;
QR result job (real rendered output).
_(A separate always-on sweep `axe_all.py`, 32 tool×theme + shared pages,
reported `violating pages: 0`.)_

### 3.3 Lighthouse (CLI 13.7.0, headless Chrome, `performance,accessibility,best-practices,seo`, authenticated `/dashboard` + `/tools/text-to-speech`, `Cookie: session=…`, `Accept-Encoding: gzip`, `--preset=desktop`, mobile `--screenEmulation` width=360 height=800 mobile=true dpr=1 + `--form-factor=mobile`)

| Run | Performance | Accessibility | Best Practices | SEO | FCP | LCP | CLS | TBT |
|---|---|---|---|---|---|---|---|---|
| tts-desktop-1366 | **100** | 99 | 100 | 100 | ~1.5s | ~0.6s | 0 | ~0s |
| tts-mobile-360 | **98** | 99 | 100 | 100 | ~1.7s | ~1.7s | 0 | ~0s |
| dashboard-desktop-1366 | **100** | 98 | 100 | 100 | ~0.9s | ~0.6s | 0 | ~0s |
| dashboard-mobile-360 | **99** | 98 | 100 | 100 | ~1.7s | ~2.6s | 0 | ~0s |

Targets: **Accessibility ≥ 95, Performance ≥ 90**. Lighthouse reports remaining
*insights* (e.g. render-blocking CSS, unused vendor CSS, cache on first
load) that don't fail thresholds; Bootstrap is vendored, not CDN, per
project CSP. Earlier baseline numbers in §2 for "before" were recorded
during this session before gzip / no-reveal / contrast fixes.

### 3.4 Visual screenshots
Screenshots generated (`shots_now.py`, `qa_full.py`, `wf_shots*`,
`wf_shots2`): light + dark; 360 / 768 / 1366 / 1920; tool / dashboard /
landing / history / job / QR result; dropzone; TTS. **Programmatic checks
verified no horizontal overflow, no `opacity:0`, rendered content, and
correct structure. Image-level visual inspection was not possible in this
environment (no image viewing); layout/responsive conclusions above rely
on measured overflow, screenshots for human follow-up.** No image in the
repo was created.

### 3.5 Re-run verification
```powershell
$env:PYTHONIOENCODING='utf-8'
.\venv\Scripts\python.exe -m pytest -q
# with server + test user + worker running, point Playwright at 127.0.0.1:5000
.\venv\Scripts\python.exe C:\Users\chhea\AppData\Local\Temp\opencode\qa_full.py
```

---

## 4. Running locally (exact commands, Windows PowerShell)

### 4.0 Prerequisites
- **Python 3.10+** (venv), **FFmpeg + FFprobe on PATH** (`ffmpeg -version`;
  `ffprobe -version`), **Redis**, internet for tools that call out
  (e.g. Video Downloader, Speech Translator) and for TTS (gTTS).
- Optional per-tool AI deps per `requirements.txt`.

### 4.1 Install
```powershell
cd "D:\Project\from Github\Sn_System\SNPro_System"
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env   # then edit FLASK_SECRET_KEY etc.
```

### 4.2 Environment (minimum)
```powershell
# .env or process env
FLASK_SECRET_KEY=change-me-to-a-long-random-string
# DATABASE_URL=sqlite:///instance/snpro.db        # or Postgres URL
CELERY_BROKER_URL=redis://localhost:6379/0
CELERY_RESULT_BACKEND=redis://localhost:6379/1
REDIS_URL=redis://localhost:6379/0
# HOST=127.0.0.1
# PORT=5000
# FLASK_DEBUG=0
```
Do **not** point tests at shared/prod Redis. Use separate DB indexes
(`redis://localhost:6379/8`, `…/9`, …) for dev/test.

### 4.3 Redis

**Option A — Docker (recommended on Windows):**
```powershell
docker run -d --name snpro-redis -p 6379:6379 redis:7-alpine
docker exec snpro-redis redis-cli ping      # expect: PONG
# later: docker stop snpro-redis; docker rm snpro-redis
```

**Option B — native Redis (Linux/macOS; Windows via WSL):**
```bash
redis-server                                # keep running
redis-cli ping                              # expect: PONG
```

**Option C — Windows native Redis-compatible server (Memurai):**
```powershell
memurai                                     # or run as service
memurai-cli ping                            # expect: PONG
```
Restart Redis if queues were poisoned; `CELERY_BROKER_URL` /
`CELERY_RESULT_BACKEND` must point at the same Redis. App checks
`/healthz` `redis`, `worker_status`, `queues.required`
(`light`, `heavy`, `whisper`), `queues.subscribed`, `queues.missing`.

### 4.4 Migrations + Flask web app
```powershell
.\venv\Scripts\python.exe -m flask --app run db upgrade

# start Flask (separate terminal)
.\venv\Scripts\python.exe run.py
```
- Serves `http://127.0.0.1:5000`
- **Restart Flask after any template / Python edit** (debug off; Jinja
  templates are cached; static `?v=` uses file mtime).
- `HOST` / `PORT` / `FLASK_DEBUG` env vars. `FLASK_DEBUG=1` disables cache
  headers; production keep `FLASK_DEBUG=0`.
- `FLASK_SECRET_KEY`, CSRF, `FORCE_HTTPS`, `SESSION_COOKIE_SECURE` per
  `.env.example`.
- Health: `Invoke-WebRequest http://127.0.0.1:5000/healthz`
  `Invoke-WebRequest http://127.0.0.1:5000/readyz`
  `Invoke-WebRequest http://127.0.0.1:5000/tools/job/1/status.json` (needs login session)

### 4.5 Celery worker (**Windows `--pool=solo`; `-P solo` alias**)
```powershell
# separate terminal, venv activated, Redis running
.\venv\Scripts\python.exe -m celery -A celery_worker.celery worker `
  --loglevel=info `
  --pool=solo `
  -Q light,heavy,whisper
```
- **Windows requires `--pool=solo`** (or `-P solo`); prefork does not work
  on Windows; do not use `gevent`/`eventlet` for this project on Windows.
- **Queues:** `light`, `heavy`, `whisper`. Consumer must match producer
  queues or jobs sit pending; `/healthz` `queues.missing` reveals it.
- One worker with all queues (command above) is fine locally. Scale later:
  ```powershell
  .\venv\Scripts\python.exe -m celery -A celery_worker.celery worker --loglevel=info --pool=solo -Q light
  .\venv\Scripts\python.exe -m celery -A celery_worker.celery worker --loglevel=info --pool=solo -Q heavy
  .\venv\Scripts\python.exe -m celery -A celery_worker.celery worker --loglevel=info --pool=solo -Q whisper
  ```
  (On Linux production you may use `--pool=prefork --concurrency=…`; **on
  Windows keep `--pool=solo`.**)
- Failed/cancelled jobs, time limits, hard/soft limits per tool
  (`TOOL_TIMEOUTS` / `metadata.timeout_seconds`, `handle_task_failure`,
  `_task_is_stopped`, `_finalize_cancelled`, `Cancelling`), cleanup, honest
  messages.

### 4.6 One-shot full local launch
```powershell
# Terminal 1
docker run -d --name snpro-redis -p 6379:6379 redis:7-alpine

# Terminal 2
.\venv\Scripts\Activate.ps1
.\venv\Scripts\python.exe -m flask --app run db upgrade
.\venv\Scripts\python.exe run.py

# Terminal 3
.\venv\Scripts\Activate.ps1
.\venv\Scripts\python.exe -m celery -A celery_worker.celery worker --loglevel=info --pool=solo -Q light,heavy,whisper
```

### 4.7 Linux / macOS equivalents
```bash
source venv/bin/activate
python -m venv venv && source venv/bin/activate && pip install -r requirements.txt
redis-server                                         # terminal 1
flask --app run db upgrade
python run.py                                        # terminal 2
celery -A celery_worker.celery worker --loglevel=info -Q light,heavy,whisper   # terminal 3
```
_(On Windows replace `python` with `.\venv\Scripts\python.exe`, `source
venv/bin/activate` with `.\venv\Scripts\Activate.ps1`, and **must** use
`--pool=solo` / `-P solo`.)_

---

## 5. Known limitations / honest notes
- **Visual image review**: no image-viewing in this environment; responsive
  + contrast + layout verified programmatically; screenshots saved for
  human review (§3.4).
- Lighthouse scores above are sampled pages on a local Werkzeug server in
  this session, not a production CDN/Gunicorn deployment; re-measure on
  target infra. Remaining Lighthouse *insights* don't fail targets.
- Bootstrap + Bootstrap Icons + Swiper vendored on disk and `git add`ed;
  nothing is fetched from a CDN at runtime for app pages. `CSP` still
  permits `cdn.jsdelivr.net` / `cdnjs.cloudflare.com` but app doesn't
  require them; repo uses nonce for inline script/style.
- Some tools require external services or optional heavy deps; validation
  and failure states are honest when those are unavailable.
- Repo test `test_celery_timeout` uses `db.drop_all()` on `instance/`;
  use a disposable `DATABASE_URL` for test runs (CI uses temp DBs).
- `git` working tree contains intentional edits + `git add`ed new assets;
  **nothing has been committed**; untracked test artifacts live under
  `instance/`, temp screenshots/logs in `C:\Users\chhea\AppData\Local\Temp\opencode\`,
  and `.pytest_cache`; test scratch `test_pages_suite.db` is removed by
  tests.
- **Test data cleanup:** QA-created test user `qa_redesign`, QR job #11,
  seeded test jobs, temp uploads/results created during verification are
  removed before finalizing; app data under `instance/` (git-ignored) is
  not part of the patch. (Any data your own runs created is untouched
  beyond removing what verification created in this session.)
