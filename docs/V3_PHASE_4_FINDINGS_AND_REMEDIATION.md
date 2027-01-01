# V3 Phase 4 — Findings and Remediation

| Finding | Severity | Evidence | Remediation | Retest |
|---|---|---|---|---|
| Public `/search` catalog route | Low | route inspection + 3.1.2 policy | Keep catalog-only; add regression test | PASS (policy) |
| Mutating `toggle-admin` backend route exists | Medium | source inspection | Kept protected (auth+admin+CSRF+confirm), UI removed; future removal requires separate authorized change | PASS (protected) |
| System Redis ping real connection attempt | Low | source inspection | Config-driven; no secrets exposed; isolated tests use memory:// | PASS (isolated) |
| Phase 3.3 warning arithmetic error | Info | 3.3.1 reconciliation | Corrected docs | FIXED |
| Untracked-files hygiene test fails due mission artifacts | Low | Tier A | Expected in dirty delivery worktree; clean-tree run would pass | KNOWN |

No critical/high unresolved security defect.