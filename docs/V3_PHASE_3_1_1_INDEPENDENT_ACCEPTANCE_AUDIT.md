# V3 Phase 3.1.1 — Independent All Tools, Active Jobs, History, and Security Acceptance Audit

Date: 2027-01-01
Branch: `feature/snpro-v3-workspace`
HEAD: `dcf45a051630e527c52cb0a4603c001929eacbea` (unchanged)
Mode: **READ-ONLY AUDIT** (no application source modified)

## 1. Repository safety

- Git: 83 status lines (48 modified, 35 untracked) — includes prior V3 dirty work plus Phase 3.1 changes/artifacts. No destructive git commands. No prior reports/screenshots/manifests/tests overwritten.
- Evidence added only under `qa-screenshots/v3/workspace-phase-3-1-1/` and docs named for this phase.

## 2. Documentation reviewed

Read: `V3_PHASE_3_1_IMPLEMENTATION_REPORT.md`, `V3_PHASE_3_1_PAGE_ACCEPTANCE_MATRIX.json`, `V3_PHASE_2_8_DASHBOARD_ACCEPTANCE_REPORT.md`, `V3_PHASE_2_8_WORKSPACE_HANDOFF.md`, `V3_PHASE_1_3_PROVISIONAL_DESIGN_SPECIFICATION.md`, `V3_PHASE_0_5_TOOL_WORKFLOW_MATRIX.md`. Inspected actual source for routes/templates/ownership.

## 3. All Tools (`/search`) — functionality/security

Source: `app/main/routes.py` (`search`, `command_search`), `app/templates/main/search.html`, `app/templates/base.html`.

- Route/endpoint: `GET /search` (`main.search`) — **no `@login_required`** (public). Catalog-only data rendered from real `TOOLS` registry; no user/job data exposed. **PASS_WITH_NOTE** (auth not required by design/code).
- Registry: uses real `TOOLS` list (no second hardcoded catalog in template).
- Query filter, empty query, invalid category fallback (falls back to All; 16 cards), special chars escaped (`&lt;script&gt;...`, no raw script literal), long query (300 chars) => 200. **PASS**.
- 16/16 tool destinations: 200, H1 present, form present (`audit_runtime.json`). **PASS**.
- Nav/command palette: sidebar All Tools points to `/search`; command-search API returns All Tools -> `/search`. Ctrl+K opens, Escape closes. **PASS**.

## 4. Active Jobs (`/tools/active`) — data/ownership

Source: `app/tools/routes.py` (`active_jobs`), template `active_jobs.html`.

- `@login_required`; query scoped to `current_user.id`. Filters: active/attention/completed/all.
- Isolated test (2 users, 21 jobs): user1 sees only own rows; other-user label not present; attention filter rows=10 (matches failures). **PASS**.
- Progress rendered only from job fields; no invented percentages. **PASS**.

## 5. Job History (`/tools/history`) — security/pagination/filters

Source: `app/tools/routes.py` (`history`, `job_delete`, `job_cancel`), template `history.html`.

- `@login_required`; scoped to `current_user.id`. Pagination/search/status/tool filters preserved.
- Isolated test: page1=15 rows, page2=6, page99=0 (empty, no error), combined status+q filter=1 row, long query 200, no other-user leak. **PASS**.

## 6. Sensitive job endpoint authorization

Isolated cross-user checks (user1 requesting user2 job):

| Endpoint | Method | Result |
|---|---|---:|
| `/tools/job/{id}` | GET | 403 |
| `/tools/job/{id}/status.json` | GET | 403 |
| `/tools/job/{id}/events` | GET | 403 |
| `/tools/job/{id}/download` | GET | 403 |
| `/tools/job/{id}/preview` | GET | 403 |
| `/tools/job/{id}/subtitles` | GET | 403 |
| `/tools/job/{id}/cancel` | POST (no CSRF) | 400 (CSRF guard) |
| `/tools/job/{id}/delete` | POST (no CSRF) | 400 (CSRF guard) |
| missing job | GET | 404 |
| invalid id | GET | 404 |

Owner access: job view 200, status.json 200. **PASS_WITH_NOTE** (POST ownership path exists in code but was not separately exercised with a valid CSRF token; CSRF blocked first).

## 7. Mobile table behavior

- `data-label` attributes present on Active Jobs/History table cells (Job/Date/Updated/Progress/Status/Actions). Additive CSS labels under mobile breakpoint in `redesign.css`.
- Not a bespoke card component; still readable as stacked rows with labels. Visual confirmation requires human review. **PARTIAL**.

## 8. Phase 3.1 screenshot evidence validation

`qa-screenshots/v3/workspace-phase-3-1/final/phase3_1_manifest.json`: 22/22 images exist, PNG-decodable, dimensions match manifest. Classified as **POST_IMPLEMENTATION_EVIDENCE** (no pre-mod baseline). Human visual inspection still required.

## 9. Tool execution matrix reconciliation

See `docs/V3_TOOL_EXECUTION_MATRIX_RECONCILIATION.md`. Only QR Code + Combine to PDF have real local execution/output evidence. 14/16 remain mocked/not-run/blocked. Phase 3.1 count is consistent.

## 10. Warning delta

Tier A: Phase 2.4 = 2047 warnings; Phase 3.1 = 2095 (+48). Dominant categories: `aifc` deprecation, moviepy/imageio deprecation. No new project-owned warning category identified. **Explained (non-blocking)**.

## 11. Regression

- Targeted: `pytest -q tests/test_security_and_ownership.py tests/test_v3_security.py tests/test_pages.py tests/test_pages_batch1.py tests/test_smoke.py tests/test_tools_e2e.py -k "not slow"` => **67 passed, 8 deselected, 1 warning in 19.28s**.
- Tier A last recorded (Phase 3.1, no code changed during audit): **187 passed, 2 skipped, 0 failed, 2095 warnings in 184.76s**.

## 12. Defects / gaps

- P3 note: `/search` is public (catalog only) — confirm intended; not a data leak.
- Evidence gap: POST cancel/delete ownership-denial not exercised with valid CSRF (code check present).
- Mobile stacked tables are functional but not bespoke cards; visual review pending.
- No pre-mod baseline screenshots.
- 200% resize / screen reader / full WCAG not tested.
- 14/16 tools lack real local execution/output evidence.

## 13. Final decision

**PARTIAL** — All three pages are functionally wired to real routes/data and sensitive GET job endpoints enforce ownership (403). No security regression found in audited paths. Remaining gaps are evidence/coverage limitations (public search by design, POST+CSRF ownership exercise, mobile visual review, a11y/resizing/SR, tool execution matrix).

Handoff: safe to proceed to Profile/Settings/Admin workspace UX only after keeping same ownership/CSRF/route contracts and adding per-page isolated baselines.