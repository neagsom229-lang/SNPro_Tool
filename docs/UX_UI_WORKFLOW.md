# SNPro — UX/UI & Workflow Design Guide

This document is the single reference for how SNPro's interface looks, feels, and guides a user from first visit to a downloaded result. It combines the **design system**, **information architecture**, **end-to-end workflows**, **accessibility standards**, and the **measured audit findings / fixes** for the 16-tool Flask + Celery media toolkit.

---

## 1. UX Principles

| Principle | How it shows up in SNPro |
|---|---|
| **One clear job per screen** | Every tool uses the same shell (`app/templates/tools/_tool_layout.html`): hero → 3-step workflow → form → live job page → result. |
| **Honest progress** | Progress comes from real worker state via SSE (`/tools/job/<id>/events`) with polling fallback; when a worker reports no percentage, the bar is indeterminate rather than inventing numbers. |
| **Fail with a next step** | Errors state what happened and always offer *Start again* / *Run this tool again*. Stale jobs show a worker-health banner with cancel/wait/retry guidance. |
| **Private by default** | Per-user storage isolation is stated in the tool hero, workflow note, and action bar — not buried in settings. |
| **Fast first paint, calm motion** | 150–200 ms transitions on transform/opacity, `prefers-reduced-motion` respected everywhere, no blocking animations. |
| **Progressive enhancement** | Server-rendered forms, status, and flash messages work without JavaScript; JS adds dropzones, live status, and micro-feedback. |

---

## 2. Information Architecture & Interface Map

```text
Marketing (logged out)
  / (landing) ──► /auth/register ──► /dashboard
       ├── /about, /contact, /terms, /privacy, /healthz
       └── /auth/login, /auth/forgot-password

Authenticated app shell (base.html: sidebar + sticky header + main + footer)
  Sidebar  : WORKSPACE (Overview, All Tools) · ACTIVITY (Recent Jobs, History)
             · ACCOUNT (Profile, Settings) · ADMIN (Dashboard, Users, Jobs, System Info)
  Header   : sidebar toggle, global tool search, theme toggle, user menu
  Dashboard: welcome → search-first tool finder → usage stats → frequently used
             → category-filterable 16-tool catalog → recent activity / onboarding
  Tool page: hero (icon, badges, title, facts, primary CTA)
             → 3-step workflow stepper → tool form + sticky mobile action bar
             → side rail (At a glance, How it works, Formats, Tips & limits, Recent runs)
  Job page : identity + status pill → live facts (elapsed, worker, tool, job)
             → 3-stage stepper → message + real progress bar → state callout
             → result preview / download / subtitles / retry / cancel
  History  : search + status chips + tool filter → responsive job table/cards → pagination
  Admin    : dashboard, users, jobs, system info
```

### Component inventory

| Component | Source | Purpose |
|---|---|---|
| Design tokens | `app/static/css/tokens.css` | Colors, semantic text colors, type/spacing/radii/elevation/motion scale; Bootstrap variable bridge for dark mode |
| App shell & dashboard | `app/static/css/redesign.css`, `style.css`, `pages/dashboard.css` | Sidebar/drawer, header, cards, stats, tool tiles, tool shell, job state, history, admin |
| Tool & job workflow | `app/static/css/workflow.css`, `pages/tool.css`, `pages/job.css` | Workflow stepper, forms, dropzone, side cards, job stepper, mobile sticky CTA |
| Marketing | `app/static/css/pages/landing.css`, `js/landing.js`, `js/3d/hero.js` | Sticky nav, 3D hero with fallback, catalog, FAQ/CTA |
| Interaction JS | `app/static/js/` | `dropzone.js` (file UX), `workflow.js` (validation, stepper, counters, copy, preview), `job-sse.js` (live job), `dashboard-filter.js`, `sidebar.js`, `theme.js`, `toasts.js`, `ai-assist.js` |

---

## 3. Design System

### 3.1 Color & contrast

Brand identity is **ink navy + warm amber** on a warm paper surface. Crucially, *text* uses separate semantic tokens so both themes pass WCAG AA (≥ 4.5:1) while fills can stay vibrant:

| Token | Light | Dark | Use |
|---|---|---|---|
| `--bg` | `#f2ede3` | `#10131c` | Page canvas |
| `--surface` | `#fbf8f2` | `#171b28` | Cards, sidebar, panels |
| `--surface-2` | `#e9e1d1` | `#232838` | Stepper pills, inset blocks |
| `--border` | `#d9cfb8` | `#2b3145` | Hairlines |
| `--text` | `#21231f` | `#eef0f5` | Primary copy |
| `--text-dim` | `#5a5346` | `#9aa2b8` | Secondary copy |
| `--accent` | `#d6912f` | `#e3a857` | Buttons, fills, focus |
| `--accent-text` | `#7a4f00` | `#f0c07a` | All amber-colored text |
| `--ok-text` / `--bad-text` / `--warn-text` | `#175c54` / `#8f2a24` / `#7a4f00` | `#6fd3c6` / `#ff8a82` / `#f0c07a` | Status copy |

Rule: **never use `--accent` as a text color**; use `--accent-text`. Bootstrap components inherit through `--bs-*` variables in `tokens.css`, preventing dark-mode contrast regressions.

### 3.2 Type, spacing, radius, motion

- **Type:** system UI stack; `--fs-xs … --fs-4xl` with fluid `clamp()` for display sizes; `--lh-tight` for headings, `--lh-base` (1.65) for prose; `--measure-prose: 65ch`.
- **Spacing:** 8 px base (`--sp-1 … --sp-16`), section rhythm `--section-y`, max content width `--container: 1200px` / `--container-wide: 1320px`.
- **Radii / elevation:** `--r-xs … --r-xl`, `--r-pill`; exactly two elevation levels `--elev-1`, `--elev-2`.
- **Motion:** `--motion-fast: 150ms`, `--motion-ui: 200ms`, `--motion-slow: 400ms`, `--ease-standard`. Only animate transform/opacity/width of progress. `@media (prefers-reduced-motion: reduce)` disables transitions, sheen, and counter animation.

### 3.3 Core interaction patterns

| Pattern | Behavior |
|---|---|
| **Theme toggle** | Persisted in `localStorage('snpro-theme')`, applied *before first paint* in `base.html` to avoid flash; defaults to OS `prefers-color-scheme`; Settings offers "Use system default". |
| **Sidebar** | Desktop collapse persisted (`snpro-sidebar-collapsed`); under 992 px becomes a drawer with backdrop, Escape-to-close, and auto-close on navigation. Active item uses path **and** hash comparison. |
| **Tool submission** | `workflow.js` validates via `checkValidity()` (form has `novalidate` so we control messaging), disables all submit buttons, sets `aria-busy`, shows a spinner on the clicked button; Ctrl/Cmd+Enter submits from anywhere in the form. `routeProgress` bar gives navigation feedback. |
| **File upload** | `dropzone.js` wraps file inputs: click/keyboard/drag-drop, client-side `accept` + size checks with inline `role="alert"` errors, multi-file reorder/remove, local media probe (dimensions/duration) before upload, `DataTransfer` sync back to `input.files`. |
| **Workflow stepper** | Step 1 active until input exists → step 1 done / step 2 active → on submit step 2 done / step 3 active. Step colors are token-driven. |
| **Job live updates** | SSE first, JSON polling fallback (5 s; 10 s on 429), single connection closed at terminal state or `pagehide`. Live status pill, progress bar, stage line, explanatory callout, error banner, stepper, and action buttons all stay in sync. |
| **Feedback** | Flash messages become dismissible toasts (`toasts.js`) with a `<noscript>` alert fallback; copy buttons confirm "Copied"; AI assist is an optional on-device enhancement. |

---

## 4. End-to-End User Workflows

### 4.1 Primary journey

```mermaid
flowchart TD
  A[Landing /] -->|Explore 16 tools| B{Authenticated?}
  B -->|No| C[Register or Sign in]
  C --> D[Dashboard]
  B -->|Yes| D
  D -->|Search / category / frequent| E[Tool page]
  E --> F[Add input: file, URL, or text]
  F --> G[Client validation + live stepper]
  G --> H{Tool mode}
  H -->|Sync: QR Code, Text to Speech| I[Instant result / download]
  H -->|Async: 14 queued tools| J[Job status page]
  J --> K[SSE / polling live progress]
  K --> L{Outcome}
  L -->|Success| M[Preview + download + Run again]
  L -->|Failure| N[Error detail + Start again]
  L -->|Stale / too long| O[Worker health banner: wait, cancel, or retry]
  O -->|Cancel| P[Cancelled state + Start again]
  I --> Q[History: search, filter, re-run, delete]
  M --> Q
  N --> Q
  P --> Q
```

### 4.2 Tool page anatomy (shared by all 16 tools)

1. **Hero:** category/AI badges, title, one-line value proposition, fact chips (input, output, processing, privacy), quick-run CTA (desktop).
2. **Workflow strip:** three numbered steps derived from `TOOLS` metadata (`meta.workflow`), with live active/done states.
3. **Form:** grouped fields with 44 px controls, inline help, character counters, dropzone hints (accepted formats + upload cap), sticky primary CTA on phones.
4. **Side rail:** *At a glance* (input/output/runs/limits), *How it works*, *Supported formats*, *Tips & limits*, *Need a hand?* (History), and *Recent runs* of this tool for a fast re-run loop.
5. **State transitions:** idle → validated input → submitting (spinner + progress bar) → job status page.

### 4.3 Job status anatomy & state machine

```mermaid
stateDiagram-v2
  [*] --> pending: form accepted + task queued
  pending --> running: worker picks up task
  pending --> cancelling: user cancels before start
  running --> cancelling: user cancels mid-run
  cancelling --> cancelled: worker stops + cleanup
  running --> success: output written
  running --> failure: exception / invalid media
  success --> [*]: download + preview + run again
  failure --> [*]: error + start again
  cancelled --> [*]: start again
```

Each state shows: status pill (screen-reader live region), elapsed time, advisory worker health, 3-stage stepper, truthful progress bar, explanatory callout, and exactly the actions that make sense (download/subtitles on success, cancel only while active, start again on failure/cancellation).

### 4.4 Async job processing (sequence)

```mermaid
sequenceDiagram
  participant U as User
  participant W as Flask Web
  participant DB as DB
  participant R as Redis
  participant C as Celery Worker
  U->>W: Submit tool form + file
  W->>W: Auth, CSRF, extension/size preflight
  W->>DB: Create Job (pending)
  W->>R: Enqueue task on light/heavy/whisper queue
  W-->>U: Redirect to /tools/job/<id>
  C->>DB: running + progress/stage updates
  U->>W: SSE /events (or /status.json fallback)
  W-->>U: Live status, progress, result preview URL
  C->>DB: success/failure/cancelled
  U->>W: Download / preview / subtitles
```

---

## 5. Responsive & Accessibility Standards

- **Breakpoints:** desktop sidebar ≥ 992 px; drawer + single-column tool layout 992–768 px; stacked workflow steps + sticky action bar ≤ 640 px; history status chips wrap and rows become cards ≤ 576 px.
- **Overflow budget:** `documentElement.scrollWidth <= window.innerWidth` on every route at 375 px and 1280 px.
- **Touch targets:** ≥ 44 px for primary controls, links used as navigation, and form inputs; ≥ 24 px for all other interactive elements (WCAG 2.5.8).
- **Keyboard:** skip-to-main link, visible focus rings, dropzone Enter/Space support, Escape closes drawer, Ctrl/Cmd+Enter submits tool forms, no inline event handlers (strict CSP with per-request nonce).
- **Screen readers:** semantic landmarks (`main`, `nav`, `aside`, `header`, `footer`), `aria-live="polite"` on status pill, messages, toasts, and job state callout; `aria-pressed` on filter chips; `aria-current="page"` on active nav; progressbar with `aria-valuenow/min/max`.
- **Contrast:** ≥ 4.5:1 for normal text and ≥ 3:1 for large text/UI borders in both themes via the semantic text tokens above.
- **Motion:** all animation stops under `prefers-reduced-motion: reduce`.

---

## 6. UX Audit: Findings & Implemented Fixes

Measured with a headless Chromium audit of 8 core routes × 2 widths (1280, 375) × 2 themes (light, dark), plus console/CSP monitoring. No console errors or CSP violations were found.

| # | Finding | Evidence | Fix |
|---|---|---|---|
| 1 | Mobile "X" drawer-close button visible on desktop | `closeVisible: true` at 1280 px on all 16 checks; `.icon-btn` declared after `.sidebar-close` overrode `display: none` | `.icon-btn.sidebar-close { display: none; }` declared after `.icon-btn`; shown only in `@media (max-width: 991.98px)` |
| 2 | Sidebar bottom admin link ("System Info") clipped by footer | `navOver: 35px` at 800 px height | Tightened group/link vertical rhythm and added thin scrollbar styling for shorter viewports |
| 3 | History page horizontal overflow on phones | `overflow: 197px` at 375 px; 458 px-wide `.btn-group` | Status filters wrap as equal-width chips; tool select full width; stacked card rows in `redesign.css` |
| 4 | Live job page showed stale "Queued" callout after completion | `job-sse.js` updated pill/progress/buttons but not `.job-state` or error alert | Added `syncStatusCopy()` keyed on status change; syncs callout, error banner, stage row, step-3 label, and title; handles `cancelling` |
| 5 | Workflow strip was decorative (step 1 always highlighted) | Static `:first-child` rule | `workflow.js` tracks real form input and submit state; `dropzone.js` dispatches `input` after programmatic file sync |
| 6 | Two competing primary CTAs visible on phone tool pages | Hero "Enhance video" + sticky action bar in same viewport | Hide duplicate hero CTA ≤ 767.98 px; sticky action bar remains the single primary action |
| 7 | Small secondary text links (22 px tall) | `View all →`, `All jobs`, `Dashboard` under 44 px | Added `.text-link` (44 px min-height, padded hit area) |
| 8 | Header search cramped at 375 px | Placeholder truncated to "Search too…" | Tighter mobile header gaps/padding and font size |
| 9 | QA dark screenshots were actually light | `tests/test_playwright_smoke.py` set `data-theme` then reloaded the page, resetting from `localStorage` | Persist `localStorage['snpro-theme']` before navigation |
| 10 | 9 health-readiness tests errored when `.env` had Postgres URL | `TypeError: Invalid argument(s) 'pool_size','max_overflow' … SQLiteDialect_pysqlite/StaticPool` | `create_app()` drops Postgres-only pool options when active URI is SQLite |
| 11 | Mojibake in README ASCII UI layout | `?upload ? process ? download?` and `?` box borders | Restored readable box-drawing diagram and arrow copy |

### Verification checklist (run after any UI change)

```powershell
.\venv\Scripts\python.exe -m pytest -q
.\venv\Scripts\python.exe -c "from app import create_app; app=create_app(); print(len(app.url_map.list_rules()), 'routes loaded')"
ruff check .
```

Browser QA: load `/`, `/dashboard`, `/tools/<slug>`, `/tools/job/<id>`, `/tools/history`, `/settings`, `/auth/login` at 1280 px and 375 px in both themes; confirm zero horizontal overflow, zero console/CSP errors, correct sidebar drawer behavior, and live job status transitions from queued → processing → completed/failed.

---

## 7. Prioritized UX Roadmap

**Done (this pass):** shell & mobile layout corrections, history responsive cards, live job state consistency, meaningful workflow stepper, touch targets, dark-mode QA fidelity, design-system documentation.

**Next (high impact):**
1. **Onboarding empty state for first-time users** — guided "Pick a tool → upload → track job" checklist on Dashboard when `stats.total_jobs == 0`.
2. **Unified tool search** — connect header search and Dashboard search to a single instant command-palette feel (keyboard `/` shortcut, category badges, recent tools).
3. **Inline server validation feedback** — map server 400/413/422 responses back to the specific field with `aria-invalid` and focus management instead of only a toast.
4. **Job list live badges on Dashboard/History** — lightweight polling for active jobs so status pills stay fresh without a full reload.
5. **Tool-to-tool chaining** — "Use this result in …" suggestions when a tool's output type matches another tool's accepted input (e.g. speech-to-text → text-to-speech, video-to-frames → images-to-video).
6. **Persistence of form options** — remember last-used non-sensitive options per tool to reduce repeat setup.
7. **Motion & contrast regression gate** — automated Playwright checks for overflow, tap targets, and computed contrast in CI.
