# V3 Phase 3.3 — Warning Analysis

## Baseline (Phase 3.2.1)

- 187 passed, 2 skipped, 0 failed, **2143 warnings**, 440.81s

## Phase 3.3 targeted run

- 67 passed, 8 deselected, 1 warning in 31.81s
- Warning: `aifc` deprecation from `speech_recognition` (inherited).

## Phase 3.3 full Tier A

- **187 passed, 2 skipped, 0 failed, 2191 warnings in 214.76s (0:03:34)**

## Comparison (CORRECTED in Phase 3.3.1)

- Prior (Phase 3.2.1): 2143 warnings.
- Current (Phase 3.3): 2191 warnings.
- Arithmetic: 2191 - 2143 = **+48** (increase), NOT -52 as previously written. The earlier "-52" was a sign/magnitude error.
- Impact: small increase (+48), still dominated by inherited dependency deprecations (`moviepy`/imageio `imread`, `speech_recognition` aifc). No project-owned warning source identified. See `docs/V3_PHASE_3_3_1_WARNING_RECONCILIATION.md`.

## New warnings

- None identified as project-owned. Phase 3.3 changes were template-only.