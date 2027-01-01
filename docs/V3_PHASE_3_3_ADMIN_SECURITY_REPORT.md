# V3 Phase 3.3 — Admin Security Report

Date: 2027-01-01
Branch: `feature/snpro-v3-workspace`
HEAD: `dcf45a051630e527c52cb0a4603c001929eacbea`

## Scope

Admin blueprint: `app/admin/routes.py` (`admin_bp`, prefix `/admin`).
Routes: `GET /admin/`, `GET /admin/jobs`, `GET /admin/users`, `POST /admin/users/<id>/toggle-admin` (existing mutating route; not used in this phase), `GET /admin/system`.
Templates: `app/templates/admin/dashboard.html`, `users.html`, `jobs.html`, `system.html`.

## Authorization

- `admin_required` decorator: aborts 403 when not authenticated or `current_user.is_admin` is false.
- All admin routes use `@login_required` + `@admin_required` (including `toggle_admin`).
- Admin nav links only rendered when `current_user.is_admin` (base template), but direct URL access is protected server-side.

## Isolated verification (temp SQLite, before create_app)

DB: `sqlite:///.../qa-screenshots/v3/workspace-phase-3-3/_tmp/admin.db` (inside temp dir = true).

Test identities (separate sessions): anonymous, ordinary user (`user1`, non-admin), admin (`adminA`).

| Endpoint | Anonymous | Ordinary user | Admin |
|---|---:|---:|---:|
| GET /admin/ | 302 -> /auth/login?next=%2Fadmin%2F | 403 | 200 |
| GET /admin/users | 302 -> login | 403 | 200 |
| GET /admin/jobs | 302 -> login | 403 | 200 |
| GET /admin/system | 302 -> login | 403 | 200 |

No protected admin data observed in ordinary-user responses (`has_admin_data` false). Anonymous redirected to login.

## Privilege tampering / mutation

- Ordinary user POST `/admin/users/<admin_id>/toggle-admin` (valid session): **403** (direct Flask confirmation). DB unchanged.
- Ordinary user POST `/profile` with injected `is_admin=1`: **302** (normal profile save path) but **no privilege escalation**; `user1.is_admin` remained false, admin remained admin.
- Admin toggle route exists (pre-existing) and is mutating; Phase 3.3 did not trigger it. UI control removed from read-only users page; route still protected by admin_required+CSRF+confirm. Recorded as security-review item (out of scope).

## Data exposure

- Admin users page: no `password_hash`/pbkdf2 strings rendered.
- Admin jobs page: no storage path exposed; shows safe metadata (id, tool, user, status, label, error_message, created_at).
- Admin system page: shows platform/runtime/disk/redis reachability (admin-only). No secrets/config values rendered.

## Limitations

- No exhaustive fuzzing of all param permutations.
- `toggle_admin` mutating route remains (protected) — not removed, only hidden from read-only UI.
- 200% text resize / screen reader / full WCAG not tested.