# V3 Pre-Push Test Report

## Commands (synchronous, completed)
- `git diff --check` — fixed 2 real EOF blank-line issues (`pytest.ini`, `tests/test_untracked_files.py`); remaining messages are LF/CRLF warnings only.
- `pytest -q --maxfail=30` — **196 passed, 2 skipped, 0 failed, 0 warnings, 382.42s (0:06:22)**.

## Skipped tests (2, pre-existing/environment-gated)
1. `tests/test_celery_config_and_integration.py` — "Prefork pool and celery worker integration skipped on Windows".
2. `tests/test_phase74_live_worker_cancel.py` — "Live Celery integration test requires explicit isolated broker/backend env vars (SNPRO_TEST_CELERY_BROKER_URL, SNPRO_TEST_CELERY_RESULT_BACKEND)".

## Warnings
0 warnings. Scoped `pytest.ini` filterwarnings target third-party deprecations only (speech_recognition aifc, moviepy/imageio imread). Project-owned warnings remain visible.

## Result
**PASS** (no failures/errors; skips explained).