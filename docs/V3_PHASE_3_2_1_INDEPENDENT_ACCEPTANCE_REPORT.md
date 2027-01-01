# V3 Phase 3.2.1 — Independent Profile and Settings Functional, Security and Regression Acceptance

Date: 2027-01-01
Branch: `feature/snpro-v3-workspace`
HEAD: `dcf45a051630e527c52cb0a4603c001929eacbea`
Mode: READ-ONLY acceptance audit (no app source modified)

## 1. Repository state

- Status: 94 lines (50 modified, 44 untracked) dirty V3 worktree preserved.
- No destructive git commands. No prior evidence overwritten.

## 2. Source review

- Profile: `app/main/routes.py` `profile()` — `@login_required`, POST reads form fields, requires current password (`check_password`), updates only `current_user.username/email` and optional password via `set_password`; uniqueness/conflict handled; no target user id.
- Settings: `settings()` — `@login_required`, renders template only; no server-side preference mutation.
- Model: `models.py` `User` has `username/email/password_hash/full_name/is_verified/is_admin` etc.; password hashed via Werkzeug.
- CSRF: global CSRFProtect enabled; profile form includes csrf token.
- Theme: `theme.js` uses `localStorage` key `snpro-theme` and `data-theme`; settings buttons supported (`data-theme-toggle`, `data-theme-system`).

## 3. Profile ownership / tampering

Isolated two-user test (temp SQLite, isolated helper): User B POSTed with injected `id/user_id/is_admin` fields and own valid CSRF. Result: B's own allowed fields updated only when valid; B not made admin; Owner A username/email unchanged. **PASS**.

## 4. Username/email validation

- Duplicate email conflict: Owner A attempt to use B's email rejected (302 redirect/flash path), Owner A email unchanged. **PASS**.
- Required/invalid cases partially covered by prior/targeted behavior; exhaustive charset/length matrix not fully enumerated. **PASS_WITH_LIMITS**.

## 5. Email-verification policy

Source-confirmed: profile route directly sets `current_user.email` and commits; no pending-email/verification flow in this route. No real email sent/tested. **SOURCE_CONFIRMED / DELIVERY NOT TESTED**.

## 6. Password change

- Wrong current password rejected.
- Missing/invalid CSRF rejected (400).
- Successful change: old password no longer works, new password works.
- Too-short new password rejected (existing password retained).
- Mismatch confirmation rejected (new password not applied). **PASS**.

## 7. CSRF

- Missing CSRF: 400.
- Invalid CSRF: 400.
- Valid CSRF + valid session: accepted. **PASS**.

## 8. Settings persistence

- Theme toggle/system controls present; `snpro-theme` localStorage + `data-theme` used by existing JS.
- Toggle persisted after reload (dark remained). **PASS**.
- No fictional server-side settings. **PASS**.

## 9. Browser/responsive evidence

Phase 3.2 baseline 8/8 and final 7/7 screenshots manifest-validated (PNG+dimensions). Final includes profile/settings desktop/mobile and error/success states. Human visual review still required.

## 10. Accessibility limitations

No full keyboard/screen-reader/200% resize/full contrast audit completed in this phase. No WCAG 2.2 conformance claim.

## 11. Regression

- Targeted (Phase 3.2): 48 passed in 51.65s.
- Full Tier A (this audit): **187 passed, 2 skipped, 0 failed, 2143 warnings in 440.81s (0:07:20)**.

## 12. Confirmed defects

- None reproducible in audited scope.

## 13. Final decision

**PASS** — Profile and Settings satisfy verified functional/security requirements for the audited scope (current-user ownership, CSRF, password verification/change, real theme persistence, no fake server settings). Remaining limits are non-blocking evidence gaps (exhaustive validation matrix, email delivery flow, full a11y/200%/SR, visual review).

## 14. Admin implementation prerequisites

- Reuse shared shell/tokens; keep admin routes `@login_required` + admin-only authorization.
- Preserve CSRF on all admin mutations.
- Scope all admin queries/actions explicitly; avoid mass-assignment from request data.
- Add isolated before/after screenshots and cross-user/admin authorization tests.