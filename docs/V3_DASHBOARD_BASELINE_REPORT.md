# V3 Dashboard Baseline Report (Phase 0.75)

Date: 2027-01-01 (local workspace)
Scope: **Baseline capture + browser interaction audit only**. No dashboard redesign. No application source/CSS/JS/template/route/model/config changes.

## A. Repository identity and before/after Git state

- Repository: `D:\Project\from Github\Sn_System\SNPro_System`
- Branch: `feature/snpro-v3-workspace`
- HEAD: `dcf45a051630e527c52cb0a4603c001929eacbea` (`dcf45a0`)
- V2 ancestor: `37b664f` (verified in Phase 0.5, read-only ancestry check)
- Reference image check: `docs/ux-reference/snpro-dashboard-reference.webp` = **MISSING** (`REFERENCE_IMAGE_MISSING — VISUAL COMPARISON BLOCKED`).

### Before/after Git state
Git state was recaptured before baseline run. No git-destructive commands used and no source files modified by this phase.

`git status --short` (captured): 46 modified tracked files + 9 untracked files (same pre-existing V3 working tree).
- Modified (46): `app/__init__.py`, `app/main/routes.py`, `app/tools/routes.py`, `app/static/css/pages/dashboard.css`, `app/static/css/redesign.css`, `app/static/css/tokens.css`, `app/static/css/workflow.css`, `app/static/js/dashboard-filter.js`, `app/templates/base.html`, `app/templates/main/dashboard.html` and other V3 templates/tests/docs (`pytest.ini`, `tests/snapshots/url_map.json`, V3-modified tests).
- Untracked (9): `app/static/js/command-palette.js`, `app/templates/tools/active_jobs.html`, `docs/UX_UI_WORKFLOW_V3.md`, `docs/V3_RELEASE_AUDIT.md`, `docs/V3_TOOL_EXECUTION_MATRIX.md`, `tests/conftest.py`, `tests/isolated_app.py`, `tests/test_isolated_factory.py`, `tests/test_v3_security.py`.

`git diff --stat` / `git diff --name-only` / `git ls-files --others --exclude-standard` were captured in-session and match the same set. No commits/pushes/branch switches.

## B. Isolated database verification evidence

**PASS (isolated temp SQLite before app creation).**

- Harness used: existing `tests/isolated_app.py` (`create_isolated_test_app`) with `SNPRO_PYTEST_ACTIVE=1`.
- DB configured before `create_app()` by `make_isolated_test_config(tmp_path, db_name=...)`.
- App created via existing isolated factory; no late DB URI override.
- Engine verification (actual):
  - `engine_url`: `sqlite:///D:/Project/from Github/Sn_System/SNPro_System/qa-screenshots/v3/dashboard-baseline-phase-0-75/run-20270101-131151/_tmp_app/baseline.db`
  - `db_file`: `D:\Project\from Github\Sn_System\SNPro_System\qa-screenshots\v3\dashboard-baseline-phase-0-75\run-20270101-131151\_tmp_app\baseline.db`
  - `tmp_root`: `D:\Project\from Github\Sn_System\SNPro_System\qa-screenshots\v3\dashboard-baseline-phase-0-75\run-20270101-131151\_tmp_app`
  - `is_sqlite`: true
  - `inside_tmp`: true
- Rejected by design: PostgreSQL/development/production DB outside temp dir would fail assertion; none observed.
- No shared Redis, no live Celery worker, no real emails, no live Google OAuth, no external/billable APIs, no production processing jobs.

## C. Browser environment

- Browser: Chromium (Playwright)
- Playwright version: `1.64.0`
- Automation: Playwright sync API, headless
- App: real Flask app served locally on `127.0.0.1` (ephemeral port) using isolated test config
- Test accounts (isolated temp DB only; no real secrets): `baseline_pop` / `baseline_empty` (fixture-created local users)
- Auth result: **PASS** (login POST redirected to `/dashboard`)
- Startup result: **PASS** (Flask served; dashboard rendered)
- Dashboard final URL: `http://127.0.0.1:<ephemeral>/dashboard`

## D. Actual screenshot manifest and counts

Artifacts (new folder, no overwrite):
- `qa-screenshots/v3/dashboard-baseline-phase-0-75/run-20270101-131151/`
- Manifest: `qa-screenshots/v3/dashboard-baseline-phase-0-75/run-20270101-131151/baseline_manifest.json`
- Responsive diagnostics: `qa-screenshots/v3/dashboard-baseline-phase-0-75/run-20270101-131151/responsive_diagnostics.json`
- Responsive summary: `qa-screenshots/v3/dashboard-baseline-phase-0-75/run-20270101-131151/responsive_summary.json`

Counts (verified):
- Screenshot PNGs: **25**
- Contact sheet PNGs: **3** (`contact-sheet-desktop.png`, `contact-sheet-tablet.png`, `contact-sheet-mobile.png`)
- Total PNGs in run folder: **28**
- Manifest screenshot entries: **25**
- Screenshots match: **true**
- All PNGs decodable: **true**
- Duplicate screenshot paths: none detected (unique filenames)

Required viewport/theme matrix (captured, populated state): 8 viewports x 2 themes = **16** screenshots.
- 1440x900 light/dark
- 1280x800 light/dark
- 1200x630 light/dark
- 1024x768 light/dark
- 768x1024 light/dark
- 390x844 light/dark
- 375x812 light/dark
- 320x720 light/dark

Additional captures:
- Desktop full-page light/dark (1440x900): 2
- Desktop empty-state light/dark (1440x900): 2
- Desktop section captures (tool catalog / active jobs panel / quick start) light/dark: 6
- Mobile nav opened (390x844 light): 1 (also interaction evidence)

## E. Dashboard behavior test results

| Test | Expected | Actual | Result |
|---|---|---|---|
| Authentication | Login redirects to dashboard | `/dashboard` reached after POST | PASS |
| Theme toggle | `data-theme` changes | `dark` -> `light` after click | PASS |
| Command palette Ctrl+K | Palette opens | `visible=true` | PASS |
| Tool search filter | Filters tools by query | `qr` => visible_count 1 | PASS |
| Category filter (Video) | Shows video tools | visible_count 6 | PASS |
| Tool launch links | Catalog cards link to tool pages | href `/tools/video-downloader` present (sample) | PASS |
| Active Jobs nav link | Link exists | present | PASS |
| Job History nav link | Link exists | present | PASS |
| Explore tools anchor/link | Link exists | present | PASS |
| Mobile nav toggle | Nav opens on mobile | toggle clicked; capture recorded | PASS |

Not fully exercised (NOT TESTED / PARTIAL): sidebar active-indication across all routes, command-search result selection navigation, theme persistence across reload/new session, user menu actions, full mobile nav link traversal, active jobs/history page navigation clicks (links existence verified only), Quick Start button destination click-through beyond presence.

## F. Responsive findings

DOM overflow diagnostics (`responsive_diagnostics.json`, 14 viewport/theme checks): `overflowX` = 0 and `offCount` = 0 for all measured viewport/theme combinations (1440x900, 1280x800, 1024x768, 768x1024, 390x844, 375x812, 320x720; light/dark).

Interpretation: **no horizontal page overflow / no sampled off-viewport interactive elements detected by automated DOM measurement**. This is not a visual polish pass; human visual inspection of screenshots/contact sheets is still required for clipping/alignment/readability issues.

## G. Console/request errors

From baseline Playwright capture:
- Console errors: **0** (filtered error/warning listener captured none)
- Page errors: **0**
- Request failures: **0**
- Bad HTTP responses (>=400): **0**

## H. CSS architecture observations (read-only)

- Active dashboard styling path: `app/static/css/tokens.css` (tokens), `app/static/css/style.css`/`components.css`/`redesign.css`/`workflow.css` (shared), `app/static/css/pages/dashboard.css` (dashboard page).
- Dashboard JS: `app/static/js/dashboard-filter.js`; command palette: `app/static/js/command-palette.js`; theme/sidebar/toasts shared JS loaded globally.
- Risk: multiple global stylesheets (`style.css`, `components.css`, `redesign.css`, `workflow.css`) can create selector-order/specificity conflicts; dashboard-specific rules in `pages/dashboard.css` reduce but do not eliminate override risk.
- No CSS changes made in this phase.

## I. Missing reference image status

- `docs/ux-reference/snpro-dashboard-reference.webp`: **MISSING**.
- No substitute used.
- **REFERENCE_IMAGE_MISSING — VISUAL COMPARISON BLOCKED**.
- No visual match claim made.

## J. Issues categorized by severity

- **P0**: None observed in isolated baseline run.
- **P1**: None confirmed by automated run (no console/page/request/HTTP failures; dashboard loads and core interactions pass).
- **P2**: Reference image missing blocks reference-driven visual acceptance (process blocker, not a runtime failure). Visual polish issues may exist but cannot be confirmed without human/image-capable screenshot review.
- **P3**: Baseline automation did not click through every nav destination; theme persistence/reload behavior not fully tested.

## K. Exact next steps

1. Provide/confirm `docs/ux-reference/snpro-dashboard-reference.webp` (or explicit approved reference path).
2. Human/image-capable review of `run-20270101-131151` screenshots/contact sheets for visual defects (spacing, alignment, contrast, clipping, hierarchy).
3. Run a small interaction-deepening pass (click-through links, command-palette selection, theme persistence reload, mobile nav destination checks) in same isolated harness.
4. Only after reference is available: implement dashboard redesign on existing V3 files with minimal targeted changes, then rerun isolated Playwright baseline-vs-after captures and compare.
5. Run relevant pytest/Tier A and update release docs with PASS/PARTIAL/BLOCKED evidence.

## Acceptance decision

**PARTIAL** — Baseline evidence is valid and isolated (DB verified, 25 screenshots + 3 contact sheets, manifest reconciled, core interactions passed, no console/request failures). Coverage is incomplete for full interaction click-throughs and visual human review; reference image is missing so visual comparison is blocked.
