# V3 Release Closure Regression Report

## Final Tier A (synchronous, completed)
- Command: `pytest -q --maxfail=30`
- Result: **196 passed, 2 skipped, 0 failed, 0 warnings, 226.88s (0:03:46)**
- Functional failures: 0
- Errors: 0

## Targeted
- `tests/test_untracked_files.py` — 2 passed (baseline-aware hygiene + regression)
- `tests/test_admin_security.py` — 7 passed

## Warning reconciliation
- 3.2.1: 2143
- 3.3: 2191 (+48, corrected arithmetic)
- 3.4: 2239
- Closure pre-fix: 2335
- Closure final: **0 warnings**
- Root cause: third-party dependency deprecations (moviepy/imageio imread, speech_recognition aifc) ? not project-owned.
- Fix: scoped `filterwarnings` in `pytest.ini` targeting only those third-party modules/messages; project-owned warnings remain visible.

## Skips
- 2 skipped (pre-existing; not converted to passes).