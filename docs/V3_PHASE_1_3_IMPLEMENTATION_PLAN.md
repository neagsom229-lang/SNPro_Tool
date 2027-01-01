# V3 Phase 1.3 — Provisional Implementation Plan

Status: PROVISIONAL (no code changes made in this phase).
Date: 2027-01-01
Branch/HEAD: `feature/snpro-v3-workspace` @ `dcf45a051630e527c52cb0a4603c001929eacbea`

## 1. Preconditions (must hold before coding)

- Preserve dirty V3 working tree; no git reset/clean/stash/restore/revert/commit/push. [REQUIRED]
- Reference image still unavailable: **no visual-match claim possible**. [EXISTING]
- Use isolated DB before `create_app()` for any browser/test app run; verify bound engine is temp SQLite. [EXISTING]
- No default PostgreSQL/Redis/Celery worker/real SMTP/live OAuth/billable APIs. [REQUIRED]

## 2. Exact file-level implementation sequence

### Step 1 — Shared visual tokens and shell (low-risk foundation)
- Files: `app/static/css/tokens.css`, `app/static/css/redesign.css`, `app/templates/base.html`.
- Work: align token usage (nav/surface/status/focus/radius/shadow), normalize header/sidebar spacing, ensure focus-visible and no decorative controls.
- Dependency: none.
- Risk: global shell regression. Mitigate by minimal selectors and page smoke checks.

### Step 2 — Sidebar and top navigation
- Files: `app/templates/base.html`, `app/static/css/redesign.css`, `app/static/js/sidebar.js`, `app/static/js/command-palette.js` (only if needed).
- Work: finalize WORKSPACE/ACTIVITY/ACCOUNT/ADMIN group visuals, active states, drawer/mobile behavior, top search trigger + Ctrl+K + theme + user menu consistency.
- Dependency: Step 1 tokens.
- Risk: nav route regressions. Mitigate by route-click Playwright checks.

### Step 3 — Dashboard hero
- Files: `app/templates/main/dashboard.html`, `app/static/css/pages/dashboard.css`.
- Work: hierarchy (eyebrow/H1/support/actions/meta), responsive 2-col to 1-col, restrained illustration.
- Dependency: Steps 1-2.
- Risk: copy implying fake capabilities. Mitigate by text review against real features.

### Step 4 — Statistics cards
- Files: `app/templates/main/dashboard.html`, `app/static/css/pages/dashboard.css` (read-only check `app/main/routes.py`).
- Work: card layout/accessibility labels/tooltips; keep metric values/definitions unchanged.
- Dependency: Step 1.
- Risk: accidental metric semantic change. Mitigate: no backend logic edits unless bug proven.

### Step 5 — Tool catalog
- Files: `app/templates/main/dashboard.html`, `app/static/css/pages/dashboard.css`, `app/static/js/dashboard-filter.js`.
- Work: search/filter UI polish, card grid, icon/name/desc/action consistency, count/empty state.
- Dependency: Step 1.
- Risk: broken filter or wrong links. Mitigate: use existing `TOOLS` loop only; verify 16 links.

### Step 6 — Active Jobs panel
- Files: `app/templates/main/dashboard.html`, `app/static/css/pages/dashboard.css` (and `app/tools/routes.py` only if display contract mismatch found).
- Work: clear state labels/progress bars/empty-populated states; links to job view/active jobs.
- Dependency: Steps 1,5 layout.
- Risk: fake progress. Mitigate: render only stored job fields.

### Step 7 — Recent Activity
- Files: `app/templates/main/dashboard.html`, `app/static/css/pages/dashboard.css`.
- Work: timeline/list readability, status chips, history link, empty state.
- Dependency: Step 6 styles.

### Step 8 — Quick Start
- Files: `app/templates/main/dashboard.html`, `app/static/css/pages/dashboard.css`.
- Work: 3-step real workflow cards/buttons; responsive wrapping.
- Dependency: Step 1.

### Step 9 — Responsive refinements
- Files: `app/static/css/redesign.css`, `app/static/css/pages/dashboard.css`, minimal template class tweaks only if required.
- Work: breakpoint tuning for 1440/1280/1200/1024/768/390/375/320; overflow/focus obscuration/mobile drawer.
- Dependency: Steps 1-8.

### Step 10 — Light/dark theme verification
- Files: mainly `tokens.css`/dashboard css fixes if needed.
- Work: contrast/semantic status/icon/button consistency in both themes.
- Dependency: Steps 1-9.

## 3. Dependencies map

- Tokens/shell -> all dashboard components.
- Sidebar/top nav -> mobile usability and command palette/theme entry points.
- Dashboard template structure -> catalog/filter JS selectors.
- Metrics/cards/activity/jobs depend on existing route context names; avoid renaming context keys.
- Job/action links depend on `tools.*` routes and ownership/CSRF behavior.

## 4. Risk assessment

| Risk | Impact | Mitigation |
|---|---|---|
| Global CSS override regressions | High | Small scoped selectors, reuse tokens, browser smoke on non-dashboard pages |
| Breaking dashboard filter/command palette | Medium | Preserve IDs/data attributes (`#toolSearch`, `.category-btn`, `.tool-item`, command palette IDs) |
| Route/context mismatch | High | No route renames; keep template variables; run pytest page/route tests |
| Fake/incorrect metrics or job states | High | Display only real DB/query values; no cosmetic backend logic changes |
| Auth/ownership/CSRF regression | Critical | No auth flow rewrite; run security/ownership tests |
| Visual improvement but poor mobile/a11y | Medium | Viewport matrix + keyboard/focus/320px/reflow checks |

## 5. Testing strategy

### During implementation (after each step)
- Focused pytest for touched area (pages/dashboard/command palette/security as relevant).
- Playwright isolated smoke for dashboard interactions (filter, command palette open/Ctrl+K, theme toggle, mobile nav, links).

### Before claiming phase complete
- Isolated Playwright screenshots: 1440/1280/1200/1024/768/390/375/320 light+dark.
- Interaction checks: all 16 tool links, active jobs/history links, profile/settings, command palette select, theme persistence reload.
- A11y checks: keyboard path, visible focus, labels/names, 320px reflow, 200% text/zoom check where possible, contrast spot checks (AA intent). No WCAG conformance claim without evidence.
- Run `pytest -q` (Tier A safe default) after executable code changes; record result.
- Run `ruff check .` / relevant lint if configured and safe; record.
- Manual/image-capable visual review required for final aesthetics; reference comparison remains BLOCKED.

## 6. Rollback-free correction strategy (dirty tree preserved)

- No git restore/reset/clean/stash. [REQUIRED]
- If a change regresses behavior: fix forward with a minimal targeted edit in the same files.
- Keep changes additive and scoped; avoid broad renames.
- Re-run the smallest failing test first, then broaden to affected suites.
- Preserve unrelated user changes by never touching unrelated hunks/files.
- Document every correction and residual risk in the phase report.

## 7. Per-component acceptance requirements

| Component | Acceptance |
|---|---|
| Shell | Sidebar/topbar render on desktop/mobile; nav links real; active/focus states visible |
| Hero | Greeting/CTAs accurate; no fake claims; responsive layout clean |
| Metrics | 4 cards show real values/labels; no backend semantic change |
| Catalog | 16 real tools from registry; search/filter works; links correct |
| Active Jobs | Real states/progress/empty state; links/actions real |
| Recent Activity | Real records/order; history link works |
| Quick Start | 3 real steps map to real workflow |
| Responsive | No horizontal overflow at required viewports |
| Theme | Light/dark both readable; persistence works |
| A11y | Keyboard/focus/labels/reflow checks pass or are reported honestly |

## 8. Deliverables for implementation phase

- Updated code (minimal/scoped) + screenshots/manifests in new run folder.
- `docs/V3_DASHBOARD_REFERENCE_IMPLEMENTATION_REPORT.md` (or phase-specific report) with PASS/PARTIAL/BLOCKED/NOT VERIFIED.
- Updated `docs/V3_RELEASE_AUDIT.md` / `docs/V3_TOOL_EXECUTION_MATRIX.md` only with real evidence.

## 9. Decision

**PASS (planning/spec readiness for provisional implementation)** — implementation sequence, risks, and tests are defined; original-reference visual match remains unavailable and must not be claimed.
