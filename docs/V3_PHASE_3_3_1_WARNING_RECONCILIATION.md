# V3 Phase 3.3.1 — Warning Reconciliation

## Issue

Phase 3.3 warning analysis stated: "Current: 2191 warnings (-52). No increase..."
This arithmetic was wrong.

## Actual numbers

| Run | Command | Collected | Passed | Failed | Skipped | Errors | Warnings | Duration | Comparable |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| Phase 3.2.1 Tier A | `pytest -q --maxfail=30` | 189 | 187 | 0 | 2 | 0 | 2143 | 440.81s | Yes (same suite shape) |
| Phase 3.3 Tier A | `pytest -q --maxfail=30` | 189 | 187 | 0 | 2 | 0 | 2191 | 214.76s | Yes (same command/suite/pass-skip counts) |

## Correct arithmetic

- 2191 - 2143 = **+48 warnings** (increase), not -52.
- Previous report had sign/magnitude error.

## Category assessment

- Dominant warnings observed in Phase 3.3 output: `moviepy.video.VideoClip` / imageio `imread` deprecation warnings (repeated during e2e), plus `speech_recognition` aifc deprecation.
- No project-owned source change in Phase 3.3 (template-only). No new app-code deprecation introduced by Phase 3.3.
- Increase (+48) is consistent with dependency/runtime deprecation emission variance in e2e paths; no project-owned warning source identified.

## Classification

- Third-party dependency warnings: dominant (moviepy/imageio, speech_recognition/aifc).
- Project-owned deprecations: none identified.
- Runtime warnings: dependency-driven.
- Test-framework warnings: none identified.
- Newly introduced by Phase 3.3: none identified.
- Unexplained: count delta (+48) small/unattributed beyond dependency variance; no failing signal.

## Action

- Corrected arithmetic in `docs/V3_PHASE_3_3_WARNING_ANALYSIS.md`.
- No warning suppression applied.