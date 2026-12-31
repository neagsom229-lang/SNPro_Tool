# SNPro — Professional UX/UI & Workflow Redesign V2

V2 transforms SNPro from an audit-fixed interface into a cohesive, professional SaaS productivity workspace. It builds on the V1 baseline documented in `docs/UX_UI_WORKFLOW.md` (kept intact) and preserves all 16 tools, backend routes, upload handling, SSE protocol, downloads, auth, and theme persistence.

---

## 1. Design Direction & Visual Identity

### Product vision
A calm, dependable workspace where a user can **find a tool → provide input → configure → submit → follow real progress → download → revisit**, with identical interaction grammar on every page.

### Identity: "Navy command rail, warm paper canvas, restrained amber action"
| Element | V1 | V2 |
|---|---|---|
| Primary navigation | Light surface, amber active tint | **Deep navy navigation rail in both themes**, amber left active indicator, clear group hierarchy, tooltips when collapsed |
| Content canvas | Warm paper / dark navy | Refined neutral surfaces with two elevation levels; no global glow or glassmorphism over content |
| Primary action | Gradient amber with shimmer & glow | **Solid amber (`--btn-primary-bg`)**, high-contrast dark ink label, 150 ms hover/focus feedback |
| Status | Two colors for active states | Distinct semantic tokens for `pending`, `running`, `cancelling`, `success`, `failure`, `cancelled` + dot indicator + text label |
| Headers | Per-page ad-hoc markup | Single `.page-header` pattern (eyebrow, title, subtitle, actions) across Dashboard, History, Settings, Profile, Admin |

### Restraint rules
- No fake analytics, fake progress, or placeholder controls.
- One obvious primary CTA per screen; hero CTA is a secondary *Configure* jump link on desktop and hidden on mobile where the sticky action bar is always present.
- Motion is 150–200 ms transform/opacity only; disabled under `prefers-reduced-motion`.
- Exactly two elevation tokens (`--elev-1`, `--elev-2`); no gradients on interactive controls.

---

## 2. Design Tokens (single source of truth)

`app/static/css/tokens.css` is now canonical. `style.css` contains only compatibility aliases (`--ink`, `--paper`, `--dur-fast`, `--shadow-*`, etc.) so legacy marketing CSS keeps working without competing definitions. `components.css` no longer uses the undefined `--ink-900` or hardcoded status colors.

| Group | Tokens | Light / Dark |
|---|---|---|
| Canvas & surfaces | `--bg`, `--surface`, `--surface-2`, `--surface-inset`, `--surface-hover` | `#f2ede3/#10131c`, `#fbf8f2/#171b28`, `#e9e1d1/#232838`, `#f4efe5/#131826` |
| Navigation | `--nav-bg`, `--nav-surface`, `--nav-border`, `--nav-text`, `--nav-text-dim`, `--nav-hover-bg`, `--nav-active-bg`, `--nav-active-border`, `--nav-accent` | `#111827/#0b101a` rail; `#e8edf7` text; `#e3a857` active bar |
| Brand & text | `--accent`, `--accent-text`, `--accent-subtle`, `--text`, `--text-dim` | `#d6912f/#e3a857`; text uses `--accent-text` (`#7a4f00/#f0c07a`) for AA contrast |
| Controls | `--control-bg`, `--control-border`, `--control-placeholder`, `--control-hover-border`, `--btn-primary-bg`, `--btn-primary-hover`, `--btn-primary-text`, `--btn-secondary-*` | `#17140c` ink on amber primary |
| Status | `--status-{pending,running,cancelling,success,failure,cancelled}-{text,bg,border}` | Distinct, AA-compliant fills/text in both themes |
| Type | `--fs-xs … --fs-4xl`, `--lh-tight/snug/base`, `--fw-regular … --fw-black`, `--measure-prose` | System UI stack, fluid display `clamp()` |
| Spacing & radius | `--sp-1 … --sp-16`, `--section-y`, `--container`, `--r-xs … --r-xl`, `--r-pill` | 8 px base |
| Elevation & motion | `--elev-1`, `--elev-2`, `--elev-nav`, `--focus-ring`, `--motion-fast/ui/slow`, `--ease-standard`, `--ease-out-soft` | 150 / 200 / 400 ms |

---

## 3. Component System

| Component | Implementation | Behavior |
|---|---|---|
| **App shell** | `base.html`, `redesign.css`, `sidebar.js` | 264 px navy rail (78 px collapsed), `title` tooltips, amber active indicator, mobile drawer (backdrop, Escape, auto-close), sticky pinned sidebar on long pages (fixed body-height flex bug) |
| **Header** | `base.html`, `redesign.css` | Solid surface, 44 px controls, global tool search, theme toggle, user menu |
| **Page header** | `.page-header`, `.page-eyebrow`, `.page-title`, `.page-subtitle`, `.page-actions` | Used by Dashboard, History, Settings, Profile, Admin |
| **Panel / section** | `.section-card`, `.panel-head`, `.panel-title`, `.panel-hint` | Renamed from `.section-title` to avoid collision with landing-page display headings |
| **Buttons** | `.btn-accent`, `.btn-outline-snpro` | 44 px min height, visible focus ring, disabled/loading states (`aria-busy`, spinner), no competing gradients |
| **Status pill** | `.status-pill.<status>` | Dot indicator + text label, semantic tokens, reduced-motion-safe pulse for `running` |
| **Form controls** | `workflow.css`, `redesign.css` | 44 px min control height, `is-invalid` + `aria-invalid`, automatic `aria-describedby` hint linking, character counters |
| **Dropzone** | `dropzone.js`, `workflow.css` | Accessible name derived from visible `<label>`, `aria-describedby` to hint, drag/drop/keyboard, type & size checks, media probe, reorder/remove with `aria-label`, `DataTransfer` sync, `file_order` index export for Combine to PDF |
| **Workflow stepper** | `_tool_layout.html`, `workflow.js` | Step 1 active → step 1 done/step 2 active on real input → step 3 active on submit |
| **Review summary** | `#toolReview`, `workflow.js` | Compact "Ready to submit" list of selected files and configured options (truncated, never fabricated) |
| **Advanced options** | `<details class="tool-advanced">` | Collapsible fine-tuning (Video Enhancer, Auto-Edit Video), preserves all form values |
| **Alerts / toasts** | `toasts.js`, `base.html` | Dismissible toasts with `<noscript>` fallback and `aria-live` |
| **Empty states** | Dashboard, History, tool side rail | Actionable next steps, honest wording (no fake data) |

---

## 4. Information Architecture & Navigation

```text
Guest marketing (/)
  └── landing → register / login → /dashboard

Authenticated app shell
  Navy rail:
    WORKSPACE  : Overview (/dashboard) · All Tools (/dashboard#all-tools)
    ACTIVITY   : Recent Jobs (/dashboard#recent-jobs) · History (/tools/history)
    ACCOUNT    : Profile (/main/profile) · Settings (/main/settings)
    ADMIN      : Dashboard · Users · Jobs · System Info  (admin only)
  Header: drawer/collapse toggle · global tool search · theme · user menu
  Content: page header → task sections → footer
```

Active state is computed from **path + hash** in `sidebar.js`; collapsed links expose a native `title` tooltip; mobile drawer has a visible close button only below 992 px.

```mermaid
flowchart LR
  A[Landing] --> B[Sign in / Register]
  B --> C[Dashboard]
  C -->|Search / category / frequent| D[Tool page]
  C -->|In progress / recent| E[Job status]
  C -->|History| F[Job history]
  D -->|Submit| E
  E -->|Download / retry / again| F
  F -->|Open job| E
  F -->|New job| D
```

---

## 5. Main User Journey & 6-Step Tool Workflow

```mermaid
flowchart TD
  S1["1. Understand<br/>hero: title, description, facts, side rail"] --> S2["2. Provide input<br/>dropzone or text/URL with validation"]
  S2 --> S3["3. Configure<br/>primary options + collapsible advanced"]
  S3 --> S4["4. Review & submit<br/>live summary, single primary CTA, validation"]
  S4 --> S5["5. Process<br/>real backend status via SSE + polling fallback"]
  S5 --> S6["6. Results<br/>preview, download, run again, history"]
  S5 -->|Failure / cancel| ERR["Clear error + Start again"]
```

**Queue classification (from actual routes):** `qr-code` and `text-to-speech` can produce immediate/synchronous results; the remaining 14 tools create a `Job` and run on `light`, `heavy`, or `whisper` Celery queues. The UI never claims completion before the backend accepts the job.

---

## 6. Dashboard: Task-Focused Information Hierarchy

Order reflects real user tasks (all data comes from the database / storage, no invented metrics):

1. **Page header** — welcome, one-line orientation, History / Admin shortcuts.
2. **In progress** (only when `pending`/`running`/`cancelling` jobs exist) — direct *Track* links to live job pages with real percentage.
3. **Get started in three steps** (only when `total_jobs == 0`) — real in-page links; disappears once the user has run a job.
4. **Find a tool** — instant search + category chips (All, Video, Audio, Images, Documents, AI), 16 tool tiles, "Clear search and filters" in the empty state.
5. **Workspace at a glance** — real totals (jobs, completed, failed, storage MB) with reduced-motion-safe counters.
6. **Frequently used / Popular tools** — heading is honest: `Frequently used` only when real usage history exists, otherwise `Popular tools`.
7. **Recent activity** — status pill + input label + timestamp + onboarding empty state.

```mermaid
flowchart TB
  D[Dashboard] --> A[In progress: live jobs]
  D --> O[First-run checklist: total_jobs = 0]
  D --> T[Find a tool: search + categories]
  D --> M[Real usage metrics]
  D --> R[Recent activity / empty state]
  A --> J[/tools/job/id]
  T --> TP[/tools/slug]
  R --> J
```

---

## 7. Job State Experience & History

### Job state machine (`tools/job_status.html` + `job-sse.js`)
```mermaid
stateDiagram-v2
  [*] --> pending: job accepted
  pending --> running: worker picks up task
  pending --> cancelling: cancel requested
  running --> cancelling: cancel requested
  cancelling --> cancelled: worker stopped + cleanup
  running --> success: output written
  running --> failure: exception
  success --> [*]: preview + download + run again
  failure --> [*]: error detail + start again
  cancelled --> [*]: start again
```

`job-sse.js` keeps **every representation** in lockstep on each state change via `syncStatusCopy()`: status pill, progress bar (`aria-valuenow`), stage row, 3-stage stepper, step-3 label, explanatory callout, error banner, action buttons, page title, and a truthful **connection indicator** (`Live updates` / `Checking status…` / `Reconnecting…` / `Connection lost — retrying` / `Up to date`). SSE is primary; JSON polling is the fallback; duplicate frames are idempotent (`lastStatus`), status-less frames (heartbeat messages) don't reset the current status, and connections close at terminal state or `pagehide`. No progress is fabricated.

`status.json` exposes real result info; on success the page shows the actual result filename plus preview / download / subtitles (when available) / *Run this tool again*.

### History (`tools/history.html` + `history-live.js`)
- Real backend filters only: search `q`, status chips, tool select, pagination.
- Desktop: structured table with semantic status pills and 44 px job title links.
- Mobile (≤ 576 px): wrapping status chips + stacked row cards, zero horizontal overflow.
- Active rows (`pending`/`running`/`cancelling`) poll `/status.json` every 8 s to refresh status pills in place; polling stops when no active rows remain.

---

## 8. Responsive Behavior

Tested at **375, 768, 1024, 1280, 1440 px × light/dark** across core routes and all 16 tool pages (114 checks):

| Breakpoint | Behavior |
|---|---|
| ≥ 992 px | 264 px pinned navy sidebar, collapsible to 78 px with tooltips; two-column tool layout (form + side rail) |
| 768–991 px | Drawer navigation with backdrop; single-column tool layout; side cards in 2 columns |
| ≤ 767 px | Hero duplicate CTA hidden; sticky bottom primary action bar; stacked workflow steps |
| ≤ 576 px | Wrapping 3×2 History status chips, stacked job cards, full-width select/header adjustments |

Ground rules: zero unintended horizontal overflow, zero clipped navigation, ≥ 44 px touch targets for important controls, one `<h1>` per page.

---

## 9. Accessibility & Interaction Quality

- **Semantic landmarks & headings:** `main`, `nav`, `header`, `aside`, `footer`, one `<h1>` per page, `.page-title` / `.panel-title` hierarchy.
- **Labels & hints:** all 16 tool forms have explicit `<label for>`; radio groups use `<fieldset>/<legend>` (Video Downloader, Combine to PDF, Auto-Edit Video); `workflow.js` and `dropzone.js` attach `.form-text`/`<small>` hints via `aria-describedby`.
- **Decorative icons:** 78 Bootstrap icons across 26 templates now carry `aria-hidden="true"`; dynamic icon buttons in `dropzone.js` have `aria-label`.
- **Keyboard:** skip-to-main link, visible focus ring (`--focus-ring`), keyboard-accessible dropzones (Enter/Space), focusable visually-hidden template radios (`:focus-within` ring), Escape closes drawer, Ctrl/Cmd+Enter submits tool forms.
- **Screen readers:** `aria-live` on toasts, status pill, job callout, connection indicator, review summary, and speech preview status; `aria-invalid` + focus on failed validation; `aria-pressed` on filter chips and preview buttons.
- **Contrast:** AA text via `--accent-text`/`--status-*-text`/`--nav-text-*`; primary button text `#17140c` on amber; no opacity-faded status text.
- **Motion:** `prefers-reduced-motion` disables transitions, sheen, pulses, and counter animations.

---

## 10. Technical Implementation Decisions

1. **Preserved backend contracts:** no route names, form field names, queue names, SSE payloads, or download/preview endpoints changed. The only backend addition is `active_jobs` / `frequent_is_usage` context for the Dashboard template.
2. **Reusable over duplicated:** 16 tool templates extend `_tool_layout.html`; shared JS/CSS handles hints, review summary, validation, stepper, dropzone accessibility, and live status. No per-tool CSS copies.
3. **Token consolidation:** `tokens.css` canonical; `style.css` aliases; removed competing `.app-sidebar`, `.app-header`, `.btn-accent`, and `.status-pill.*` overrides; removed undefined `--ink-900`.
4. **Fixed real workflow bugs discovered during redesign:**
   - `body { height: 100% }` capped `.app-shell` at 100vh, so the sticky sidebar scrolled away on long pages → body height auto + `.app-shell { flex: 1 0 auto }`.
   - `dropzone.js` wrote a JSON filename array into `#file-order-input`, while `combine_pdf` backend expects comma-separated original indices → file reorder buttons now actually control PDF page order.
   - `auto_edit_video.html` had a second clip upload handler fighting `dropzone.js` → removed duplicate handling; reused shared dropzone (validation, reorder/remove with aria-labels, media probe).
   - `.section-title` collision between landing display headings and dashboard panels → renamed V2 panel classes.
   - Mojibake fixed in `admin/dashboard.html`, `admin/system.html`, `main/profile.html`, `redesign.css`.
5. **No new runtime dependencies:** plain CSS + vanilla JS under the existing per-request CSP nonce.

---

## 11. QA Evidence & Verification

### Automated checks executed
| Check | Result |
|---|---|
| `pytest -q` (full suite) | **165 passed, 2 skipped** (baseline preserved; Playwright smoke, E2E tools, cancellation, security, broker isolation, health/readiness; `tests/test_v2_regressions.py` covers Combine to PDF reorder `file_order` export and status-less SSE frames) |
| `ruff check .` | **All checks passed** |
| Playwright layout audit (`v2_audit.py`) | **114 checks** (5 widths × 2 themes × core routes + 16 tools at 375/1280): **0 errors, 0 overflow, 0 sidebar clipping, 0 small-target flags, 1 `<h1>` per page** |
| V2 interaction QA (`v2_qa.py`) | 0 console/CSP errors; dropzone file row + derived `aria-label` ("Choose a file for Video file"); review summary shows selected file; stepper advances; invalid required field marked `is-invalid`; success download + result filename; SSE success/failure sync & connection indicator |

### Screenshots (`qa-screenshots/v2/`)
23 screenshots + `qa_report.json`, including:
- `dashboard_1280_light.png`, `dashboard_1280_dark.png`, `dashboard_375_light.png`, `dashboard_375_dark.png`, `dashboard_768_*`
- `tool_page_1280_light.png`, `tool_page_1280_dark.png`, `tool_page_375_light.png`
- `file_selection_1280_light.png`, `configuration_1280_light.png`
- `job_processing_1280_light.png`, `job_processing_1280_dark.png`, `job_success_1280_light.png`
- `history_1280_light.png`, `history_1280_dark.png`, `history_375_light.png`, `history_375_dark.png`, `history_768_*`
- `mobile_nav_375_light.png`, `mobile_nav_375_dark.png`, `collapsed_sidebar_1280_light.png`

Compared with the V1 screenshots in `qa-screenshots/`, V2 replaces the light app sidebar with a persistent navy rail in both themes, removes decorative gradients/shimmer from buttons, adds a task-focused "In progress" / first-run dashboard, groups advanced options, adds a live submission summary and job connection indicator, and fixes sticky navigation on long pages.

---

## 12. Honest Limitations

- **History sorting** is not exposed by the backend (`q`, `status`, `tool`, `page` only); V2 does not fake sort controls.
- **Upload progress percentage** is not streamed by the current upload path; client-side validation, media probing, and route progress bar provide honest feedback without inventing a percentage.
- **Estimated time remaining** is not reliably available from worker progress; V2 shows elapsed time and a stale-job warning instead of fabricated ETAs.
- **Auto-Edit Video template preview** remains page-specific (its live JSON-driven preview), while the surrounding tool shell, dropzone, stepper, validation, and submit flow are now fully shared.
