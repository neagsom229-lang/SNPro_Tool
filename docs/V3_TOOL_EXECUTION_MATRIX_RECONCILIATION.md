# V3 Tool Execution Matrix Reconciliation

Date: 2027-01-01
Mode: read-only reconciliation (no external APIs, no billable services, no production jobs)

## Sources

- `docs/V3_PHASE_0_5_TOOL_WORKFLOW_MATRIX.md` (Phase 0.5 static/source audit)
- `docs/V3_PHASE_3_1_IMPLEMENTATION_REPORT.md` (Phase 3.1)
- Targeted test evidence: `pytest -q tests/test_tools_e2e.py -k "not slow"` (selected e2e tests pass; many use mocks)

## Definition reconciliation

| Label | Meaning |
|---|---|
| SOURCE_VERIFIED | Route/handler/registry/template wiring inspected in source. |
| ROUTE_VERIFIED | Route exists and responds as expected. |
| TEMPLATE_VERIFIED | Template exists/renders. |
| MOCKED_EXECUTION_TESTED | Automated test exercises handler/task path with mocks/stubs (not real external/service execution). |
| REAL_LOCAL_EXECUTION_TESTED | Real local execution on isolated app with local inputs/deps (no external billable API). |
| OUTPUT_VERIFIED | Real output artifact/content validated. |
| BLOCKED | Requires external service, GPU/heavy model, network source, or unsafe env. |

## Reconciled matrix (16 tools)

| Tool | Source/Route/Template | Mocked E2E tests exist | Real local execution/output evidence | Status |
|---|---:|---:|---:|---|
| Video Downloader | Yes | Yes (mocked) | No | BLOCKED (network/yt-dlp source) |
| Speech to Text | Yes | Yes (mocked) | No | BLOCKED (model/runtime) |
| Video to Frames | Yes | Yes | No | NOT VERIFIED (real run) |
| PDF to Word | Yes | Yes | No | NOT VERIFIED (real run) |
| Images to Video | Yes | Yes (mocked/partial) | No | BLOCKED (heavy/media/AI deps) |
| QR Code Generator | Yes | Yes | **Yes** (Phase 0.5 targeted e2e) | REAL_LOCAL_EXECUTION_TESTED + OUTPUT_VERIFIED |
| Text to Speech | Yes | Yes (mocked gTTS) | No | BLOCKED (provider/network in real mode) |
| AI Background Remover | Yes | Yes | No | BLOCKED (model/runtime) |
| AI Background Replacer | Yes | Yes | No | BLOCKED (model/runtime) |
| Photo Repair | Yes | Yes | No | BLOCKED (heavy model) |
| Audio Remover | Yes | Yes | No | NOT VERIFIED (real run) |
| Video Enhancer | Yes | Yes | No | BLOCKED (heavy ffmpeg/model) |
| Speech Translator | Yes | Yes (mocked) | No | BLOCKED (AI pipeline) |
| Combine to PDF | Yes | Yes | **Yes** (Phase 0.5 targeted e2e) | REAL_LOCAL_EXECUTION_TESTED + OUTPUT_VERIFIED |
| Video Speech Translator | Yes | Yes (mocked) | No | BLOCKED (AI pipeline) |
| Auto-Edit Video | Yes | Yes | No | BLOCKED (heavy/media/AI deps) |

## Reconciliation note

The Phase 3.1 report statement "15/16 tools lack real execution/output evidence" is **consistent** with Phase 0.5: only **QR Code Generator** and **Combine to PDF** have real local execution/output evidence. The earlier "2 local tools" reference matches these same two. No count inflation.

## Warning delta

- Phase 2.4 Tier A: 2047 warnings.
- Phase 3.1 Tier A: 2095 warnings (+48).
- Observed dominant categories (same as prior): `aifc` DeprecationWarning from `speech_recognition`; repeated `moviepy.video.VideoClip` imageio `imread` deprecation warnings during e2e. No new project-owned warning category identified in sampled output. Delta is consistent with dependency deprecation emission volume, not a new app regression. (No warning suppression applied.)