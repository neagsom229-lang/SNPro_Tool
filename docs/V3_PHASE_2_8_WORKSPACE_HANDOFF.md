# V3 Phase 2.8 — Workspace Handoff

Date: 2027-01-01
Branch: `feature/snpro-v3-workspace` (HEAD `dcf45a051630e527c52cb0a4603c001929eacbea`, dirty V3 work preserved)

## Purpose

Hand off the accepted dashboard baseline so remaining workspace pages can adopt the same design language without breaking routes, jobs, auth, or the 16 real tool workflows.

## Accepted dashboard components (reuse)

- **Shell:** `app/templates/base.html` (sidebar/topbar/main slot, command palette trigger, theme toggle, account menu, toast/flash source).
- **Tokens/theme:** `app/static/css/tokens.css`, `app/static/css/redesign.css`, `app/static/css/components.css`, `app/static/css/workflow.css`.
- **Dashboard page:** `app/templates/main/dashboard.html` + `app/static/css/pages/dashboard.css` + `app/static/js/dashboard-filter.js` (catalog state machine: disclosure/clear/reset/manual-clear locked).
- **Behavior:** `app/static/js/theme.js`, `sidebar.js` (desktop collapse + mobile drawer with focus management), `command-palette.js`.
- **Tool layout:** `app/templates/tools/_tool_layout.html` for the 16 tool pages.

## Backend integrations / data sources (preserve)

- Dashboard: `app/main/routes.py` (`dashboard()` / `_dashboard_metrics()`), real `User`/`Job` data.
- Catalog: `app/tools/registry.py` + TOOLS passed to templates.
- Jobs: `/tools/active`, `/tools/history`, job status/detail/download routes in `app/tools/routes.py`; SSE/job polling as existing.
- Auth: `app/auth/routes.py` (CSRF, login/register/verify/reset, Google OAuth config-gated).
- Admin: `app/admin/*` routes/templates.

## Preserved routes/contracts

Do not rename routes, form field names, CSRF tokens, session/token handling, SSE/job protocol, upload/download endpoints, or tool slugs. Keep ownership checks (`current_user`/admin) and fail-closed guards.

## Shared design rules for remaining pages

- Reuse base shell and tokens; do not create parallel navs/themes.
- Use page-specific content inside existing layout patterns (landing/about/contact/terms/privacy/auth/profile/settings/admin/history/job detail/results).
- Keep status/empty/loading/error states real and accessible.
- Mobile-first responsive behavior; no horizontal overflow at 320px.

## Files not to duplicate unnecessarily

- Do not copy sidebar/topbar markup into pages; extend `base.html` blocks.
- Do not fork theme JS/CSS tokens per page.
- Do not create alternate tool registries/catalog JS.
- Do not add new DB config paths; use `tests/isolated_app.py` for tests.

## Existing tests/guards to protect

- `tests/isolated_app.py`, `tests/test_isolated_factory.py`, `app/__init__.py` DB safety guard.
- Tier A baseline: `pytest -q` (last recorded 187 passed, 2 skipped, 0 failed).
- Dashboard/catalog/tool-page tests in `tests/test_pages_smoke.py`, `tests/test_tool_page_ux.py`, related route tests.
- Any change to shell/sidebar JS should be covered by targeted browser smoke + relevant pytest.

## Remaining limitations (explicit)

- 200% text resize: NOT_TESTED (needs real browser UI zoom; manual procedure in Phase 2.8 report).
- Screen reader: NOT_TESTED/NOT_AVAILABLE (NVDA not found).
- Contrast/focus/target coverage: PARTIAL (no sampled failures, incomplete inventory).
- Original dashboard reference image: missing/unregistered; no visual-match claim.
- 15/16 tools lack real local execution/output validation evidence (QR + Combine PDF only).

## Next implementation order

1. Workspace pages using shared shell/tokens (profile/settings/history/job detail/admin first where risk is highest).
2. Landing/auth/public pages.
3. Per-tool page UX consistency checks without changing backend contracts.
4. Real tool verification matrix with safe isolated/local fixtures; billable/OAuth/Redis-worker cases remain BLOCKED unless explicitly authorized.
