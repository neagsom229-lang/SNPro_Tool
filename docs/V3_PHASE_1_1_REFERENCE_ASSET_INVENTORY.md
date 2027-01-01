# V3 Phase 1.1 — Reference Asset Inventory

Date: 2027-01-01
Scope: Read-only asset discovery. No source code/templates/CSS/JS/config/models/tests/QA evidence modified.

## 1. Repository safety evidence

- Repository: `D:\Project\from Github\Sn_System\SNPro_System`
- Branch: `feature/snpro-v3-workspace`
- HEAD: `dcf45a051630e527c52cb0a4603c001929eacbea`

### `git status --short` (complete)
```
 M app/__init__.py
 M app/main/routes.py
 M app/static/css/pages/dashboard.css
 M app/static/css/redesign.css
 M app/static/css/tokens.css
 M app/static/css/workflow.css
 M app/static/js/dashboard-filter.js
 M app/templates/admin/jobs.html
 M app/templates/admin/system.html
 M app/templates/admin/users.html
 M app/templates/auth/forgot_password.html
 M app/templates/auth/login.html
 M app/templates/auth/register.html
 M app/templates/auth/reset_password.html
 M app/templates/base.html
 M app/templates/main/about.html
 M app/templates/main/dashboard.html
 M app/templates/main/landing.html
 M app/templates/main/page.html
 M app/templates/main/search.html
 M app/templates/tools/_tool_layout.html
 M app/templates/tools/job_status.html
 M app/tools/routes.py
 M pytest.ini
 M tests/snapshots/url_map.json
 M tests/test_celery_broker_isolation_guard.py
 M tests/test_celery_config_and_integration.py
 M tests/test_celery_timeout.py
 M tests/test_cleanup_and_quotas.py
 M tests/test_fallback_and_landing.py
 M tests/test_google_oauth.py
 M tests/test_health_readiness.py
 M tests/test_input_validation.py
 M tests/test_monolith_split.py
 M tests/test_pages.py
 M tests/test_pages_batch1.py
 M tests/test_phase74_cancel_lifecycle.py
 M tests/test_phase74_live_worker_cancel.py
 M tests/test_phase76_cancel_safety.py
 M tests/test_phase77_cancel_races.py
 M tests/test_playwright_smoke.py
 M tests/test_security_and_ownership.py
 M tests/test_smoke.py
 M tests/test_tools_e2e.py
 M tests/test_untracked_files.py
 M tests/test_v2_regressions.py
?? app/static/js/command-palette.js
?? app/templates/tools/active_jobs.html
?? docs/UX_UI_WORKFLOW_V3.md
?? docs/V3_DASHBOARD_BASELINE_CLOSURE_REPORT.md
?? docs/V3_DASHBOARD_BASELINE_REPORT.md
?? docs/V3_PHASE_0_5_ARCHITECTURE_AUDIT.md
?? docs/V3_PHASE_0_5_TOOL_WORKFLOW_MATRIX.md
?? docs/V3_PHASE_1_REFERENCE_READINESS_REPORT.md
?? docs/V3_RELEASE_AUDIT.md
?? docs/V3_TOOL_EXECUTION_MATRIX.md
?? tests/conftest.py
?? tests/isolated_app.py
?? tests/test_isolated_factory.py
?? tests/test_v3_security.py
```

- Modified files: 46. Untracked files: 13 (at time of this check; includes prior Phase 0.5/0.75/0.9/1 reports). All preserved.

## 2. Expected reference path check

- Expected: `docs/ux-reference/snpro-dashboard-reference.webp`
- Result: **MISSING** (`docs/ux-reference/` directory not present; no matching file).
- No file created/copied/converted.

## 3. Search locations and method

Searched recursively for `*.webp, *.png, *.jpg, *.jpeg, *.avif, *.gif, *.svg`.

Excluded (irrelevant/generated/data): `.git`, `node_modules`, `.venv`, `venv`, `__pycache__`, `.pytest_cache`, `build`, `dist`, `qa-screenshots` (generated QA evidence), `storage` (app runtime/user output data), `bench_out`/`bench_inputs` (benchmark/test data).

Prioritized/covered: `docs/`, `app/static/`, project root, and any name matches for `reference/dashboard/workspace/ui/ux/design/mockup/screenshot/inspiration/snpro-dashboard`.

## 4. Candidate count

- Plausible reference candidates (non-excluded, relevant locations/name patterns): **8**
- No `.webp` reference file found.
- No file named `snpro-dashboard-reference*` found.
- No dashboard/workspace/mockup/inspiration/reference UI image found.

## 5. Candidate metadata and SHA-256

| # | Repo-relative path | Filename | Ext | Size (bytes) | W x H | Aspect | SHA-256 | Openable (PIL) | Identity |
|---|---|---|---:|---:|---:|---:|---|---|---|
| 1 | `docs/audio.svg` | audio.svg | .svg | 1680 | n/a | n/a | `6281d145427b2d0873765b4c70d8e518c0887a8825460eeb4fa7f5998855db61` | No (PIL cannot identify SVG) | UNCONFIRMED_CANDIDATE (not a dashboard reference; docs icon) |
| 2 | `docs/banner.gif` | banner.gif | .gif | 343668 | 1200x420 | 20:7 (2.8571) | `ee62738d042c566a36ad92482f2d13dbbb9cb1ac87c5b40863184084e8897da3` | Yes (GIF) | UNCONFIRMED_CANDIDATE (project banner, not dashboard reference) |
| 3 | `docs/docs.svg` | docs.svg | .svg | 1662 | n/a | n/a | `ba214008721647da840f5408a642a235fd0c829bc87158b1a2020dc21543179c` | No (PIL cannot identify SVG) | UNCONFIRMED_CANDIDATE (docs icon) |
| 4 | `docs/image.svg` | image.svg | .svg | 1670 | n/a | n/a | `d11f7cbc9f1af51ca2272a4844267108899150eede9a373dc0bef43b1a92ab6b` | No (PIL cannot identify SVG) | UNCONFIRMED_CANDIDATE (docs icon) |
| 5 | `docs/video.svg` | video.svg | .svg | 1644 | n/a | n/a | `464abc9d37fabc4968018131a7e3aa163822e32037a6f179059ce5b2562fb1eb` | No (PIL cannot identify SVG) | UNCONFIRMED_CANDIDATE (docs icon) |
| 6 | `docs/workflow.svg` | workflow.svg | .svg | 4685 | n/a | n/a | `ac52368ef58b1ed19c8a772abe7a61354be00cf9bea1e6fd27a5b2e22c755ad1` | No (PIL cannot identify SVG) | UNCONFIRMED_CANDIDATE (docs diagram) |
| 7 | `app/static/apple-touch-icon.png` | apple-touch-icon.png | .png | 67 | n/a | n/a | `bf6e855b67618763d38f0cd8c2ab5ea9aed7b28f4475939f040e4e3ac016bedc` | No (PIL cannot identify) | UNCONFIRMED_CANDIDATE (app icon, not reference) |
| 8 | `app/static/img/og-snpro.png` | og-snpro.png | .png | 33437 | 1200x630 | 40:21 (1.9048) | `11c0eb95a26393b1b2e638b7c21ffe7c5dab971bb7af99839ab66a2fdf02bc09` | Yes (PNG) | UNCONFIRMED_CANDIDATE (OG/social image, not dashboard workspace reference) |

Notes:
- PIL could not identify SVGs and the 67-byte apple-touch-icon; no conversion/repair attempted.
- `storage/` and `bench_out/` contain many generated job/test images (excluded as runtime/benchmark outputs, not reference candidates). `qa-screenshots/` excluded as generated QA evidence.

## 6. Confirmed original vs unconfirmed

- Confirmed original reference: **NONE** (no trustworthy source evidence; user has not confirmed any candidate).
- All 8 candidates: **UNCONFIRMED_CANDIDATE**. None are labeled ORIGINAL_REFERENCE.

## 7. Image inspection capability

- **IMAGE_INSPECTION_UNAVAILABLE** in this text-only runtime for visual similarity/acceptance judgments.
- Basic metadata (dimensions/format) was readable via PIL for raster candidates; visual content was not inspected.

## 8. Can next stage proceed?

**No.** Reference-driven design specification cannot proceed without the original user-supplied reference image.

## 9. Exact action required from user

1. Provide the original dashboard reference image supplied for this task.
2. Place it at the canonical path: `docs/ux-reference/snpro-dashboard-reference.webp` (preferred), or tell the agent the exact path where you placed it.
3. Do not use a substitute/approximation unless you explicitly confirm it is the intended reference.
4. After placement, rerun Phase 1 reference intake with an image-capable reviewer/agent to produce `docs/V3_DASHBOARD_REFERENCE_SPECIFICATION.md`.

## Final decision

**NOT_FOUND** — no suitable original dashboard reference image was found in the repository (expected path missing; no matching webp/reference/dashboard mockup candidate). Candidates found are only unrelated project/docs/app icons/images and are all UNCONFIRMED_CANDIDATE.
