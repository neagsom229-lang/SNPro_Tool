# Database Migrations & Backup/Recovery (SNPro)

## Status (audited 2026-12-07, local dev)
- **Engine in use (verified):** SQLite (`instance/snpro.db`).
- **PostgreSQL:** configured by `DATABASE_URL` support in code/config, but **not runtime-verified** in this audit. Do not claim PostgreSQL production readiness without a real Postgres migration/restore drill.
- **Migration tooling present:** Flask-Migrate/Alembic (`migrations/`, `env.py`, `alembic.ini`), `migrate.init_app(app, db)`.
- **Current gap:** no versioned migration files existed before baseline; real DB had empty `alembic_version` table.
- **Startup behavior (important):** `create_app()` still calls `db.create_all()` when `users` table is missing. This is legacy bootstrap behavior and conflicts with migration-first workflows. For migration-managed environments, treat `create_all()` as legacy fallback, not the source of schema truth.

## Current schema (confirmed from real SQLite DB, read-only)
Tables: `users`, `jobs`, `alembic_version`.
- `users`: id PK, username/email unique indexed, auth/verification/reset/lockout timestamps, is_admin/is_verified/failed_login_attempts non-null.
- `jobs`: id PK, user_id FK -> users.id indexed, tool/status/progress/message/input_label/result_path/task_id/timestamps/stage/result_meta/error_message, indexes on task_id, user_id, (user_id,status).
- Job statuses used by app: `pending`, `running`, `success`, `failure`, `cancelling`, `cancelled` (status is VARCHAR(20), schema-compatible).

## Baseline migration
- Added: `migrations/versions/001_baseline.py` (revision `001_baseline`).
- Represents current confirmed `users` + `jobs` schema.
- Verified on disposable SQLite DB: upgrade created `users` and `jobs` with matching columns/indexes; schema matched real DB columns/nullability for users/jobs.

## Safe adoption for an existing database (DO NOT blindly stamp)
Only stamp after schema comparison confirms the DB matches the baseline.

1. **Backup first** (see below). Never test on the real DB.
2. Compare existing DB schema to baseline/model (tables, columns, types, nullability, PK/FK/indexes, unique constraints).
3. If schema matches baseline exactly, stamp the copy/target DB to `001_baseline`:
   - `flask --app run db stamp 001_baseline`
4. If schema differs, create a reviewed migration that bridges the diff; do not stamp.

**Note:** running `flask db upgrade` on this project invokes `create_app()`, which may run `db.create_all()` when `users` is missing. For controlled migration testing, use an isolated copy and verify behavior.

## Fresh database (target migration-first flow)
- Preferred (after migration-first startup is adopted): `flask --app run db upgrade`
- Current local reality: fresh DB may also be created by legacy `db.create_all()` at app startup. Do not rely on this for production schema governance.

## Backup procedure

### SQLite (verified on disposable copy)
Use SQLite online backup API (consistent for live DB) or a verified offline copy when app is stopped.

Example (offline, app stopped / no writes): copy `instance/snpro.db` to timestamped backup and verify restore.
Example (online, preferred for live app): Python `sqlite3` backup API.

Verified in audit (disposable copy):
- Created backup via `sqlite3.Connection.backup()`
- Restored to separate temp location
- Verified tables present and row counts readable (`users=0`, `jobs=0` on audited dev DB)

Do **not** claim backup readiness from a raw file copy during active writes.

### PostgreSQL (not verified in this audit)
Use `pg_dump`/`pg_restore` (or managed snapshot tooling) and perform a restore drill into a separate database before release.

## Restore / failed-migration recovery
1. Stop app/workers.
2. Preserve failed DB copy for diagnosis.
3. Restore latest verified backup to a new DB location.
4. Point app to restored DB (or replace file in controlled maintenance window).
5. Verify users/jobs counts and key records.
6. Re-run migration only after root-cause fix on a disposable copy.

## Operational prerequisites for production
- Move to migration-first startup (disable/guard legacy `db.create_all()` in managed environments).
- Verify PostgreSQL migration + restore drill.
- Add automated backup schedule and restore verification.
- Do not run destructive migrations without backup.
