# V3 Phase 3.1.2 — Public Catalog Policy and Cross-User POST Authorization Verification

Date: 2027-01-01
Branch: `feature/snpro-v3-workspace`
HEAD: `dcf45a051630e527c52cb0a4603c001929eacbea` (unchanged)
Mode: SECURITY VERIFICATION (no backend source code changed)

## 1. Repository safety

- Git: dirty V3 worktree preserved (status count increased by this phase's evidence/docs only). No destructive git commands. No prior reports/screenshots/manifests overwritten.
- New evidence: `qa-screenshots/v3/workspace-phase-3-1-2/post_ownership_results.json`.

## 2. Environment / isolation

- Used `tests/isolated_app.py`; temp SQLite configured before `create_app()`.
- Engine verified: `sqlite:///.../workspace-phase-3-1-2/_tmp/sec.db` inside temp dir (`inside_tmp=true`).
- CSRF remained enabled (`WTF_CSRF_ENABLED=True`). Rate limiter disabled for deterministic test only.
- No dev/prod PostgreSQL, no Redis, no live Celery workers, no SMTP, no live OAuth, no external billable APIs.

## 3. Test subjects

- Owner A (`ownerA`, id=1) and Non-owner B (`otherB`, id=2), separate authenticated Flask test client sessions (no shared cookies).
- Disposable Owner A jobs created in temp DB/storage:
  - job 1 (pending) for cancel test, result file present.
  - job 2 (success) for delete test, result file present.
  - job 3 (pending) for owner-authorized cancel control.

## 4. Public /search policy

- Anonymous GET `/search` = 200; authenticated = 200; anonymous query = 200.
- Anonymous response contained catalog tool names but **no** usernames, **no** job labels, **no** storage root/path, **no** secrets.
- Anonymous tool destination (`/tools/qr-code`) redirected to login (302).
- Policy: **PUBLIC catalog acceptable** (catalog-only data). See `docs/V3_PHASE_3_1_2_PUBLIC_SEARCH_POLICY.md`.

## 5. Valid-CSRF cross-user cancel

- Non-owner B obtained valid CSRF token from own session.
- `POST /tools/job/1/cancel` as B with B's valid CSRF => **403**.
- Before/after (job 1): status remained `pending`, owner remained A, result file remained present. No mutation. **PASS**.

## 6. Valid-CSRF cross-user delete

- `POST /tools/job/2/delete` as B with B's valid CSRF => **403**.
- Before/after (job 2): job still existed, status `success`, owner A, result file still present. No cleanup/deletion. **PASS**.

## 7. Owner-authorized control

- `POST /tools/job/3/cancel` as Owner A with A's valid CSRF => **302** to `/tools/job/3`.
- Job 3 transitioned to `cancelled`; result file cleaned up (file exists false). This confirms owner route+CSRF path works for the safe local no-task-id case. No Redis/Celery worker involved. **PASS (route authorization/mutation path; external worker side effect not exercised)**.

## 8. Side effects / integrity

- Job count remained 3; owner job count 3. No unrelated jobs affected.
- No worker/broker side effects triggered (no running task ids; no external services).

## 9. Regression

- Existing targeted security/pages/smoke tests already green in Phase 3.1.1 (`67 passed, 8 deselected`). No source changes in this phase, so Tier A not rerun.

## 10. Remaining limitations

- Cross-user POST ownership tested for cancel/delete; not exhaustively for every POST endpoint.
- Owner delete authorized path not separately exercised (cancel control used); delete handler has same ownership+CSRF structure and non-owner delete was blocked.
- Public-search policy relies on template/context discipline; add regression test in future.

## Final decision

**PASS** — public catalog policy explicitly established (catalog-only, no private data) and both valid-CSRF cross-user mutation checks (cancel/delete) prove unauthorized actions cannot modify or delete another user's job or files.