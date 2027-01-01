# V3 Phase 0.5 — Architecture Audit (Read-Only)

Date: 2027-01-01
Branch: `feature/snpro-v3-workspace`
HEAD: `dcf45a051630e527c52cb0a4603c001929eacbea`
V2 ancestor: `37b664f` (git merge-base --is-ancestor exit 0)
Status: **PARTIAL** (architecture understood enough for careful implementation; visual reference image missing; full 16-tool real exec/output not verified).

## A. Verified repository state
- `git status --short`: 46 modified tracked files + 9 untracked V3/test/doc files (see git output captured in session). No destructive git commands used.
- Dirty work preserved, including: `app/main/routes.py`, `app/tools/routes.py`, `app/templates/base.html`, `app/templates/main/dashboard.html`, `app/static/css/*`, `app/static/js/dashboard-filter.js`, auth/admin templates, tests, and untracked `app/static/js/command-palette.js`, `app/templates/tools/active_jobs.html`, `docs/UX_UI_WORKFLOW_V3.md`, `docs/V3_RELEASE_AUDIT.md`, `docs/V3_TOOL_EXECUTION_MATRIX.md`, `tests/conftest.py`, `tests/isolated_app.py`, `tests/test_isolated_factory.py`, `tests/test_v3_security.py`.

## B. Complete application architecture map (source-verified)
- App factory: `app/__init__.py` `create_app(config_class=Config)`; loads config, checks secrets, sets proxy, creates dirs, initializes `db/login_manager/csrf/migrate/limiter/celery`, imports models, registers blueprints (`main`, `auth`, `tools`, `admin`), applies security headers/CSP nonce, request logging, health endpoints. Includes pytest-isolated DB guard (`SNPRO_PYTEST_ACTIVE` + `ISOLATED_TEST_DB`) before `db.init_app`.
- Config: `config.py` (`Config`, env-driven DB/secret/CSRF/cookie/limits/storage/Celery settings).
- Extensions: `extensions.py` (db, login, csrf, migrate, limiter, celery).
- Models: `models.py` (`User`, `Job` with `user_id`, `tool`, `status`, `progress`, `message`, `result_path`, `task_id`, timestamps; user/status index).
- Blueprints/routes:
  - `app/main/routes.py`: landing/about/contact/legal/dashboard/search/command-search/debug/health/admin-helper routes.
  - `app/tools/routes.py`: 16 tool endpoints, job status/events/download/preview/subtitles/cancel/delete, active jobs, history, generic slug page.
  - `app/auth/*`: auth flows (login/register/logout/forgot/reset/google callback/email verify) — present in tree; details partially inspected.
  - `app/admin/*`: admin pages (users/jobs/system templates modified) — present.

## C. Complete 16-tool registry and workflow matrix
- See `docs/V3_PHASE_0_5_TOOL_WORKFLOW_MATRIX.md`.
- 16/16 registry entries in `app/main/routes.py` (`TOOLS`) with slug/name/icon/desc/category/job_tool/benefit/metadata.
- 16/16 tool templates present under `app/templates/tools/`.
- 16/16 tool routes present in `app/tools/routes.py`.
- Real local execution/output evidence in workspace: QR Code, Combine to PDF (targeted e2e). Others blocked/not-run for real exec in this phase.

## D. End-to-end processing lifecycle (verified path)
`Dashboard/Tool Catalog -> /tools/<slug> (GET) -> form/JS submit (POST) -> validation/storage/quota checks (tools routes/tasks helpers) -> Job row created (`models.Job`) -> Celery task or processing path -> progress/status persisted -> job status page `/tools/job/<id>` + `/status.json` + SSE `/events` -> preview/download `/download` (and subtitles where applicable) -> history/active listings.`
- Ownership/security: job endpoints check auth and user scoping (`tests/test_v3_security.py` covers cross-user 404/no-leakage and auth requirements for status/view/download/preview/cancel/delete; command-search/active jobs also scoped).
- CSRF: enabled globally (`CSRFProtect`); forms include CSRF tokens.
- File storage: per-user dirs under configured storage root (`config.user_dir` usage seen).

## E. Dashboard component and data map
- Route: `main.dashboard` (`app/main/routes.py:644`), login required.
- Data: recent jobs, aggregated status counts, real storage bytes (`os.walk` user root), frequent tools (real usage rows mapped to TOOLS; fallback first 4), active jobs (pending/running/cancelling), recent completed (success/failure/cancelled), `_dashboard_metrics()` real values.
- Template: `app/templates/main/dashboard.html` — hero, 4 metric cards, tool catalog (search/filter/cards linking to `tools.tool_page`), active jobs side panel with progress bars/track links, recent activity, quick start.
- JS: `app/static/js/dashboard-filter.js` (filter/search UI) and page hooks in template.
- CSS: `app/static/css/pages/dashboard.css`, shared tokens/redesign/workflow CSS.
- Nav/search: `base.html` includes command palette (`command-palette.js`), grouped sidebar/workspace nav, theme toggle.

## F. Workspace page and navigation map
- Main: landing `/`, about `/about`, contact/terms/privacy, dashboard `/dashboard`, search.
- Tools: `/tools/<slug>` pages, `/tools/active`, `/tools/history`, `/tools/job/<id>`.
- Auth: login/register/forgot/reset/logout/google callback/verify routes.
- Admin: admin users/jobs/system templates (routes exist in admin blueprint).
- All routes must remain user-owned where applicable; admin-only controls hidden/rejected for non-admin.

## G. Design-system inventory
- Tokens: `app/static/css/tokens.css` (CSS variables for color/surface/text/radius/shadow etc.).
- Shared: `app/static/css/style.css`/`redesign.css`/`workflow.css`/component/page CSS.
- Icons: Bootstrap Icons (`bi-*`) used throughout.
- Themes: light/dark via `data-theme` and localStorage/JS (`base.html` + theme logic).
- Responsive: dashboard/tool/auth layouts use grid/flex breakpoints in `dashboard.css`/`redesign.css`.
- Risk: some V3 overrides can conflict across pages; changes must be targeted and verified.

## H. Existing test infrastructure and safety assessment
- Safe isolated helper: `tests/isolated_app.py` (`make_isolated_test_config` / `create_isolated_test_app`) creates temp sqlite config before `create_app()`.
- Pytest guard: `tests/conftest.py` sets `SNPRO_PYTEST_ACTIVE=1`; `app/__init__.py` rejects unmarked app creation in pytest.
- Safety tests: `tests/test_isolated_factory.py` pass.
- Browser tests: Playwright smoke/regression tests exist; converted to isolated pattern in modified tests.
- Latest verified Tier A: 189 collected, 187 passed, 2 skipped, 0 failed, 0 errors (default run; Tier B integration skipped safely).
- DB safety: no default Postgres used by default pytest path; do not run app with default config then override DB.

## I. Security and ownership observations
- Auth required for dashboard/tool/job history/active jobs.
- User scoping on command search, active jobs, job view/status/download/preview/cancel/delete covered by `tests/test_v3_security.py`.
- CSRF enabled; templates include tokens.
- CSP nonce used (`base.html` script nonce / security headers in app factory).
- No secrets exposed in reports.

## J. Existing defects and technical risks
- Reference image missing: `docs/ux-reference/snpro-dashboard-reference.webp` absent (blocks reference-driven visual redesign acceptance).
- Visual review cannot be completed by image-incapable runtime (contact sheets exist but human/image-capable review pending).
- Full 16-tool real execution/output not verified (only QR/Combine PDF local targeted evidence).
- Google live OAuth blocked/not verified.
- Tier B disposable Redis/worker integration blocked.
- Historical DB owner verification (`batch1`/`verifyuser`) unknown.
- Large dirty working tree: high regression risk; changes must be minimal and targeted.

## K. Missing dependencies or verification blockers
- Missing reference image file.
- No image-capable visual inspection in this runtime.
- No disposable Redis for Tier B.
- No authorized live OAuth/external API credentials.

## L. Recommended implementation sequence
1. Obtain/confirm reference image at `docs/ux-reference/snpro-dashboard-reference.webp`.
2. Capture baseline screenshots of current dashboard (isolated DB, local app) at required breakpoints/light+dark before redesign.
3. Build a component map (sidebar/topbar/hero/metrics/catalog/active-jobs/recent/quickstart) against existing templates/routes.
4. Apply token-level/shared-layout changes first; then dashboard-specific components; avoid breaking tool routes/job flows.
5. Verify every interactive element with Playwright + real routes (isolated DB).
6. Run targeted tests after each change; rerun Tier A after executable source changes.
7. Produce visual QA manifest and mark visual review PENDING HUMAN REVIEW if no image-capable reviewer.

## Required decision
**PARTIAL** — Functional architecture is sufficiently understood to begin careful implementation, but reference-image-driven visual acceptance is blocked (missing reference image) and full 16-tool real execution/visual inspection remain incomplete.
