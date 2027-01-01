# V3 Phase 3.4 — Security Regression Report

## Covered

- Admin route authorization (anon redirect, ordinary 403, admin 200) — automated pytest.
- Admin data leakage checks (no password_hash/pbkdf2, scoped data) — automated.
- Toggle-admin mutation endpoint: ordinary/anon blocked; CSRF missing returns 400 when CSRF enabled.
- Existing ownership/CSRF/job lifecycle protections: covered by existing suites (`test_security_and_ownership.py`, `test_v3_security.py`) and Phase 3.1.2/3.2.1 audits.

## Not regressed

- No auth/role model changes.
- No production config/DB changes.

## Remaining risk

- `toggle_admin` mutating backend route remains (protected). Read-only UI maintained.
- System page performs Redis ping to configured broker (real connection attempt by design; isolated tests use memory://).
- Full live-worker/Redis/SMTP/OAuth not tested.