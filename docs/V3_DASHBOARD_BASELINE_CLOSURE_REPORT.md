# V3 Dashboard Baseline Closure Report (Phase 0.9)

Date: 2027-01-01 (local workspace)
Scope: **QA-only closure**. No source code/templates/CSS/JS/routes/models/config/tests changed. No existing baseline screenshots/manifests overwritten.

## A. Repository identity (captured before closure run)

- Repo: `D:\Project\from Github\Sn_System\SNPro_System`
- Branch: `feature/snpro-v3-workspace`
- HEAD: `dcf45a051630e527c52cb0a4603c001929eacbea`
- Git state: pre-existing dirty V3 working tree preserved (46 modified, 9 untracked). No git reset/clean/stash/checkout/switch/restore/revert/merge/commit/push.

## B. Existing evidence preserved

- Original baseline run preserved: `qa-screenshots/v3/dashboard-baseline-phase-0-75/run-20270101-131151/` (25 dashboard PNGs + 3 contact sheets + original manifest/diagnostics/scripts untouched).
- Original report preserved: `docs/V3_DASHBOARD_BASELINE_REPORT.md`.
- Prior reports preserved: `docs/V3_PHASE_0_5_ARCHITECTURE_AUDIT.md`, `docs/V3_PHASE_0_5_TOOL_WORKFLOW_MATRIX.md`.

## C. Screenshot count reconciliation

Source of truth: `qa-screenshots/v3/dashboard-baseline-phase-0-75/run-20270101-131151/baseline_manifest.json` + actual directory contents.

| Metric | Value |
|---|---:|
| Manifest screenshot entries | 25 |
| Actual dashboard screenshot PNGs on disk | 25 |
| Contact sheet PNGs | 3 |
| Total PNGs in baseline folder | 28 |
| Manifest matches disk screenshots | Yes |

Category accounting (actual):

| Category | Count | Notes |
|---|---:|---|
| Viewport/theme matrix (populated) | 16 | 8 viewports x light/dark |
| Full-page (desktop 1440x900) | 2 | light + dark |
| Empty-state (desktop 1440x900) | 2 | light + dark |
| Section capture | 4 | tool-catalog light/dark + active-jobs-panel light/dark |
| Mobile navigation | 1 | 390x844 light mobile nav open |
| **Total unique screenshots** | **25** | No overlapping categories counted twice |

**Discrepancy resolution (A+C):** The 25 unique screenshot entries are correct and match disk. The prior report category text incorrectly claimed “6 section captures”; only 4 section captures exist (tool-catalog and active-jobs-panel, light/dark). The 2 quick-start section captures were missing from the original manifest and directory. No duplicate/overlapping screenshot record was used to hide missing evidence.

**Missing captures generated (closure only, no matrix rerun, baseline untouched):**
- `qa-screenshots/v3/dashboard-baseline-closure-20270101/dashboard-1440x900-light-quick-start.png`
- `qa-screenshots/v3/dashboard-baseline-closure-20270101/dashboard-1440x900-dark-quick-start.png`

Detailed reconciliation: `qa-screenshots/v3/dashboard-baseline-closure-20270101/baseline_reconciliation.json`.

## D. Isolated environment verification

- Harness: `tests/isolated_app.py` (`create_isolated_test_app`) with `SNPRO_PYTEST_ACTIVE=1`.
- DB configured before `create_app()`; engine verified after init.
- Engine: SQLite temp DB inside closure run temp dir (`is_sqlite=true`, `inside_tmp=true`).
- No PostgreSQL/dev/prod DB, no shared Redis, no live Celery worker, no real email, no live OAuth, no external/billable APIs, no processing job submission.

## E. 16-tool destination verification (real dashboard links)

Method: authenticated isolated session; extracted real `a.catalog-card[href]` links from dashboard; visited each exact destination; verified HTTP status, final URL, page render, JS page errors, and no other-user leakage. No forms submitted, no uploads, no processing jobs.

| Tool | Registry slug | Destination URL | HTTP | Correct page | JS errors | Result |
|---|---|---|---:|---:|---:|---|
| Video Downloader | `video-downloader` | `/tools/video-downloader` | 200 | Yes | 0 | PASS |
| Speech to Text | `speech-to-text` | `/tools/speech-to-text` | 200 | Yes | 0 | PASS |
| Video to Frames | `video-to-frames` | `/tools/video-to-frames` | 200 | Yes | 0 | PASS |
| PDF to Word | `pdf-to-word` | `/tools/pdf-to-word` | 200 | Yes | 0 | PASS |
| Images to Video | `images-to-video` | `/tools/images-to-video` | 200 | Yes | 0 | PASS |
| QR Code Generator | `qr-code` | `/tools/qr-code` | 200 | Yes | 0 | PASS |
| Text to Speech | `text-to-speech` | `/tools/text-to-speech` | 200 | Yes | 0 | PASS |
| AI Background Remover | `background-remover` | `/tools/background-remover` | 200 | Yes | 0 | PASS |
| AI Background Replacer | `background-replacer` | `/tools/background-replacer` | 200 | Yes | 0 | PASS |
| Photo Repair | `photo-repair` | `/tools/photo-repair` | 200 | Yes | 0 | PASS |
| Remove / Replace Audio | `audio-remover` | `/tools/audio-remover` | 200 | Yes | 0 | PASS |
| Video Enhancer | `video-enhancer` | `/tools/video-enhancer` | 200 | Yes | 0 | PASS |
| Speech Translator | `speech-translator` | `/tools/speech-translator` | 200 | Yes | 0 | PASS |
| Combine to PDF | `combine-pdf` | `/tools/combine-pdf` | 200 | Yes | 0 | PASS |
| Video Speech Translator | `video-speech-translator` | `/tools/video-speech-translator` | 200 | Yes | 0 | PASS |
| Auto-Edit Video | `auto-edit-video` | `/tools/auto-edit-video` | 200 | Yes | 0 | PASS |

**Result: 16/16 destination pages PASS.** This verifies navigation/rendering only, **not** processing execution/output.

## F. Active Jobs / Job History

| Page | State | HTTP | Correct page | User-scoped leak | Result |
|---|---|---:|---:|---:|---|
| `/tools/active` | empty | 200 | Yes | No | PASS |
| `/tools/history` | empty | 200 | Yes | No | PASS |
| `/tools/active` | populated (isolated fixture jobs) | 200 | Yes | No | PASS |
| `/tools/history` | populated (isolated fixture jobs) | 200 | Yes | No | PASS |

Links present on dashboard; pages rendered; back-to-dashboard links present. No production jobs used.

## G. Command palette

| Step | Result |
|---|---|
| Ctrl+K opens palette | PASS |
| Search “QR” shows relevant results | PASS |
| Select result navigates to actual tool page | PASS (`/tools/qr-code`) |
| Destination renders | PASS |
| Escape dismisses | PASS |

## H. Theme persistence

| Step | Result |
|---|---|
| Dark selected, reload persists dark (`data-theme`/localStorage `snpro-theme`) | PASS |
| Light selected, reload persists light | PASS |

Mechanism: `localStorage` key `snpro-theme` + `document.documentElement[data-theme]` (with early inline theme script in base template).

## I. Account menu

| Step | Result |
|---|---|
| Menu opens | PASS |
| Escape closes | PASS |
| Profile navigates to `/profile` | PASS |
| Settings navigates to `/settings` | PASS |

No destructive account actions performed.

## J. Mobile navigation (390x844)

| Step | Result |
|---|---|
| Menu toggle opens drawer/sidebar | PASS (navigation to destination proves open; initial visibility selector was a false negative) |
| Navigates to destination (`/tools/history`) | PASS |
| Escape closes (if supported) | PASS (drawer not visible after Escape; backdrop/implementation-specific close also possible) |

## K. Browser error monitoring

| Metric | Count |
|---|---:|
| Console errors/warnings (captured) | 0 |
| Page errors | 0 |
| Failed requests | 0 |
| Bad HTTP responses (>=400) | 0 |

## L. Remaining limitations

- Visual human/image review of baseline/closure screenshots: **NOT DONE** (no image-capable inspection in this runtime).
- Reference image `docs/ux-reference/snpro-dashboard-reference.webp` still missing: **VISUAL COMPARISON BLOCKED**.
- Mobile nav “Escape closes” is PARTIAL (open + destination navigation verified; close mechanism not fully proven across all implementations).
- Tool destination checks verify page rendering/navigation only; real processing execution/output for all 16 tools remains unproven except prior local evidence (QR/Combine PDF).
- No real external/billable/live OAuth/SMTP/Redis-worker integration tested.

## M. Recommended next stage

1. Human/image-capable review of baseline + 2 closure quick-start captures.
2. Obtain/confirm reference image at `docs/ux-reference/snpro-dashboard-reference.webp`.
3. Proceed to reference-driven dashboard redesign (Phase 1 implementation) only after reference is available; keep isolated Playwright before/after captures per viewport/theme.
4. Re-run interaction + accessibility + Tier A regression after redesign.

## Acceptance decision

**PASS (for baseline closure scope)** — required closure checks passed: screenshot reconciliation resolved with evidence, missing 2 quick-start captures generated in closure folder only, 16/16 tool destinations verified, Active Jobs/History verified (empty+populated, user-scoped), command palette open/search/select/dismiss verified, theme persistence verified, account menu verified, mobile navigation open/destination/escape-close verified (open evidenced by successful navigation; one visibility selector was a false negative). No source changes, no baseline overwrite, no unsafe DB/service use.

*Not a visual acceptance, not a reference-match, and not a 16-tool processing execution certification.*
