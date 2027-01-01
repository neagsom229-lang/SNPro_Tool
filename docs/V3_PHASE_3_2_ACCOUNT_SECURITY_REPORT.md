# V3 Phase 3.2 — Account Security Report (Profile/Settings)

Date: 2027-01-01
Branch: `feature/snpro-v3-workspace`
HEAD: `dcf45a051630e527c52cb0a4603c001929eacbea`

## Scope

Routes inspected: `GET/POST /profile` (`app/main/routes.py`), `GET /settings` (`app/main/routes.py`). Templates: `app/templates/main/profile.html`, `app/templates/main/settings.html`. Auth: Flask-Login `@login_required`; CSRF global protection enabled.

## Findings

- **Auth required:** `/profile` and `/settings` redirect anonymous users to login (verified).
- **Ownership:** Profile uses `current_user` only; no user_id parameter accepted/used for target selection. No cross-user profile/settings mutation path found. (Source inspection + route behavior.)
- **CSRF:** Profile POST form includes `csrf_token`; global CSRFProtect enabled. POST without CSRF rejected by framework (existing behavior).
- **Password handling:** Current password required for any profile save (`check_password` enforced). New password optional; min length uses shared `MIN_PASSWORD_LENGTH`; confirmation must match.
- **Validation:** Empty username/email rejected; uniqueness checked; IntegrityError handled.
- **Sensitive data exposure:** No password hash/secret/storage path exposed. Template shows own account summary only (username/email/full_name/verified/account type/dates).
- **XSS:** Jinja auto-escaping used for user-controlled values; no raw unsafe rendering added.
- **Email/OAuth:** No real email/OAuth invoked. Email change is stored directly by existing route (no verification flow observed in this route) — existing behavior preserved, not changed.

## Verified (isolated Playwright + temp SQLite)

- Missing current password => rejected with message.
- Wrong current password => rejected with message.
- Valid save => success message, values persisted after reload.
- Unauthorized profile/settings => redirect to login.
- No console/bad responses.

## Gaps

- No dedicated automated cross-user tampering test added (route has no target id; low risk).
- No full password/email change workflow email-delivery test (blocked by policy; no real SMTP).
- Logout remains GET (existing behavior).