# V3 Phase 4 — Regression Report

## Executed

- `tests/test_admin_security.py` — 7 passed.
- `tests/test_security_and_ownership.py tests/test_v3_security.py tests/test_pages.py tests/test_pages_batch1.py tests/test_smoke.py tests/test_tools_e2e.py -k "not slow"` — 67 passed, 8 deselected, 1 warning (Phase 3.3.1 run).
- Full Tier A (`pytest -q --maxfail=30`) — 193 passed, 2 skipped, 1 failed, 2239 warnings, 190.92s.

## Failure classification

- `test_untracked_files.py::test_no_untracked_files_left_behind` — **hygiene/environment artifact**, caused by required mission deliverables in dirty worktree. Not a product/security regression.

## Functional result

**No functional regression observed.**