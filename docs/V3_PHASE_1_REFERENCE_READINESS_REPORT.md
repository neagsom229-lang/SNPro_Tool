# V3 Phase 1 — Reference Intake & Implementation Readiness Report

Date: 2027-01-01
Stage: **Design specification and readiness only** (no application source code changes).

## 1. Repository safety

- Repo: `D:\Project\from Github\Sn_System\SNPro_System`
- Branch: `feature/snpro-v3-workspace`
- HEAD: `dcf45a051630e527c52cb0a4603c001929eacbea` (expected, verified)
- Working tree: pre-existing dirty V3 state preserved (46 modified, 9 untracked). No reset/clean/stash/discard/revert/switch/merge/commit/push performed.
- Existing baseline/closure/report artifacts preserved; no overwrites.

## 2. Original reference image

- Expected asset: `docs/ux-reference/snpro-dashboard-reference.webp`
- Check result: **MISSING** (`Exists=false`).
- Integrity/format/dimensions/aspect/file-size/open check: **NOT POSSIBLE** (file does not exist).
- No file was replaced, converted, or modified. No similarly named screenshot was substituted.

**Status:** `REFERENCE_MISSING — DESIGN_SPECIFICATION_BLOCKED`

## 3. Image inspection capability

- Runtime image-input/visual inspection: **UNAVAILABLE** in this text-only execution context.
- No visual inspection claimed from filename, metadata, HTML, or CSS.
- An actual image-capable human reviewer (or image-input-capable agent) must inspect the original reference once provided.

**Status:** `IMAGE_INSPECTION_UNAVAILABLE — EXTERNAL VISUAL REVIEW REQUIRED`

## 4. Baseline evidence used (preserved)

Read/used:
- `docs/V3_PHASE_0_5_ARCHITECTURE_AUDIT.md`
- `docs/V3_PHASE_0_5_TOOL_WORKFLOW_MATRIX.md`
- `docs/V3_DASHBOARD_BASELINE_REPORT.md`
- `docs/V3_DASHBOARD_BASELINE_CLOSURE_REPORT.md`

Preserved baseline/closure artifacts:
- `qa-screenshots/v3/dashboard-baseline-phase-0-75/run-20270101-131151/` (original baseline; 25 dashboard PNGs + 3 contact sheets + `baseline_manifest.json` + diagnostics)
- `qa-screenshots/v3/dashboard-baseline-closure-20270101/` (closure; reconciliation/tool-nav/interaction/browser-error JSON + 2 quick-start PNGs)

Manifest separation: original baseline manifest remains in run-20270101-131151; closure reconciliation/report JSONs remain in closure folder. No baseline regeneration performed.

## 5. Existing design-system compatibility (source-inspected)

### Key files
- Tokens/shared: `app/static/css/tokens.css`, `app/static/css/redesign.css`, `app/static/css/components.css`, `app/static/css/style.css`, `app/static/css/workflow.css`
- Dashboard page: `app/static/css/pages/dashboard.css`, `app/templates/main/dashboard.html`, `app/static/js/dashboard-filter.js`
- Shell/global: `app/templates/base.html`, `app/static/js/command-palette.js`, `app/static/js/theme.js`, `app/static/js/sidebar.js`

### Observations (OBSERVED)
- Token-driven styling exists in `tokens.css` (colors/surfaces/radii/shadows/typography variables used by V3).
- Shared/global layers are multiple (`style.css`, `components.css`, `redesign.css`, `workflow.css`) loaded in base layout; dashboard adds page CSS (`pages/dashboard.css`).
- Theme behavior uses `data-theme` on document element + localStorage key `snpro-theme` (verified in closure).
- Command palette and dashboard filter are real JS components already wired.
- Responsive behavior is implemented via existing grid/flex/breakpoints in dashboard/redesign CSS (baseline DOM checks found no horizontal overflow in measured viewports).

### Risks (OBSERVED/INFERRED)
- Multiple global stylesheets create selector-order/specificity conflict risk for a redesign.
- Dashboard has page-specific CSS, but shell/topbar/sidebar styles are shared; redesign must avoid regressions on non-dashboard pages.

### Recommendation
- **Extend existing design system first** (tokens + dashboard page CSS + minimal shared shell adjustments) rather than replacing CSS architecture. A new system is not justified before proving extension cannot satisfy the reference.

## 6. Component-to-source-file map (functional, OBSERVED)

| Component | Real source(s) | Real function/data |
|---|---|---|
| App shell/sidebar/topbar | `app/templates/base.html`, `app/static/css/redesign.css`, `app/static/js/sidebar.js` | Navigation, theme toggle, user menu, command palette trigger |
| Command palette | `app/static/js/command-palette.js`, `app/main/routes.py` (`/api/command-search`) | Real tool/page search + navigation |
| Dashboard route/data | `app/main/routes.py` (`dashboard`, `_dashboard_metrics`) | Real user-scoped Job metrics/counts/recent/frequent/storage |
| Dashboard hero/metrics/catalog/activity/quick start | `app/templates/main/dashboard.html`, `app/static/css/pages/dashboard.css` | Renders real `metrics`, `tools`, `active_jobs`, `recent_jobs`, `popular_tools` |
| Tool catalog filter/search | `app/static/js/dashboard-filter.js` | Client-side category/search filtering over rendered cards |
| Tool destinations | `app/main/routes.py` `TOOLS` registry, `app/tools/routes.py` `tool_page/<slug>` | 16 real tool routes verified in closure |
| Active Jobs page | `app/tools/routes.py` (`/tools/active`), `app/templates/tools/active_jobs.html` | Real user-scoped active jobs |
| Job history | `app/tools/routes.py` (`/tools/history`) | Real user-scoped history |
| Job lifecycle | `app/tools/routes.py` (`/job/<id>`, status/events/download/preview/cancel/delete), `models.Job` | Real job state/progress/ownership/CSRF |
| Auth/account | `app/auth/*`, `app/templates/base.html` menu | Login/session/profile/settings/logout |
| Theme | `base.html` inline script + `app/static/js/theme.js` + localStorage | Persisted light/dark |

## 7. Functional contract (must preserve)

- Dashboard metrics must remain backed by real user-scoped `Job` queries/storage calculations (`_dashboard_metrics`, dashboard route). No invented numbers.
- Tool catalog must remain backed by `TOOLS` registry (16 tools) and real `tools.tool_page` links.
- Command palette must keep real `/api/command-search` behavior and real navigation.
- Active Jobs/Recent Activity must show real user-owned job state/progress/timestamps; empty/populated states must be real.
- Quick Start actions must route to real destinations.
- Theme persistence must preserve existing `snpro-theme`/`data-theme` mechanism.
- Preserve auth, CSRF, user ownership, job lifecycle, SSE, file processing, result retrieval, admin-only controls.

## 8. Redesign acceptance criteria (to be finalized after reference inspection)

### Must be measurable after implementation
- Desktop/tablet/mobile layout matches approved reference proportions at agreed breakpoints (1440/1280/1200/1024/768/390/375/320 as baseline set) — **visual comparison requires image-capable human review**.
- Light/dark theme parity for all dashboard components.
- All 16 tool cards/links navigate to correct real routes.
- Command palette, filters, theme toggle, account menu, mobile nav remain functional.
- Active Jobs/Recent Activity/Quick Start use real data/routes and preserve empty+populated states.
- No horizontal overflow/regressions in measured responsive viewports.
- Keyboard/focus/accessibility checks pass for dashboard controls (human + automated where possible).

### Requires human visual inspection
- Pixel/proportion matching to reference image.
- Typography/spacing/visual hierarchy fidelity.
- Iconography/illustration/style match.
- Perceived polish/contrast/readability in both themes.

## 9. Design specification status

`docs/V3_DASHBOARD_REFERENCE_SPECIFICATION.md` was **NOT created** because the original reference image is missing and genuine image inspection is unavailable. Creating a spec now would violate the “do not invent visual design specification / do not claim visual inspection” rule.

## 10. Implementation prerequisites

1. Provide original reference image at `docs/ux-reference/snpro-dashboard-reference.webp` (or confirmed authoritative path).
2. Image-capable reviewer/agent inspects the reference and produces `docs/V3_DASHBOARD_REFERENCE_SPECIFICATION.md` with OBSERVED/INFERRED/PROPOSED/UNKNOWN labels.
3. Confirm design contract against real component map (this report section 6) before coding.
4. Implement only after spec approval: extend existing tokens/page CSS/shared shell minimally; preserve routes/data/ownership.
5. Run isolated before/after Playwright captures + interaction checks + Tier A regression; obtain human visual review.

## 11. Remaining blockers

- **REFERENCE_MISSING — DESIGN_SPECIFICATION_BLOCKED** (`docs/ux-reference/snpro-dashboard-reference.webp` absent).
- **IMAGE_INSPECTION_UNAVAILABLE — EXTERNAL VISUAL REVIEW REQUIRED** (this runtime cannot visually inspect image content).
- Visual acceptance remains human/image-capable review dependent.

## 12. Final decision

**BLOCKED** — original reference is missing and genuine image inspection is unavailable in this runtime, so a truthful reference-driven visual design contract cannot be established yet. Repository safety is intact and baseline/closure evidence is ready for the next stage once the reference is provided and inspected.
