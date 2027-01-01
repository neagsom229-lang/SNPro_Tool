# V3 Phase 3.1.2 — Public Search / All Tools Catalog Policy

Date: 2027-01-01
Branch: `feature/snpro-v3-workspace`
HEAD: `dcf45a051630e527c52cb0a4603c001929eacbea`

## Scope

Route inspected: `GET /search` (`app/main/routes.py`, `main.search`). Template: `app/templates/main/search.html`. Related: `main.command_search` (`/api/command-search`, `@login_required`), tool routes (`@login_required`).

## Evidence (isolated test, temp SQLite)

- Anonymous `GET /search` => 200.
- Authenticated `GET /search` => 200.
- Anonymous `GET /search?q=qr&category=Document` => 200.
- Authenticated query => 200.
- Anonymous HTML contains tool catalog entries (e.g. "QR Code Generator") but **no** owner/other usernames, **no** job labels, **no** storage root/path, **no** secrets.
- Anonymous `GET /tools/qr-code` => 302 redirect to `/auth/login?next=%2Ftools%2Fqr-code` (tool destination enforces auth).

## Policy decision

**PUBLIC (ACCEPTED WITH EXPLICIT LIMITS).**

Rationale:
- `/search` exposes only approved public catalog data from the in-code `TOOLS` registry (name/desc/category/icon/slug) plus the user-supplied query/category echo (escaped).
- No user-specific records, job data, account fields, filesystem paths, config, or credentials are rendered.
- Tool execution pages remain authenticated (`@login_required`).
- Command palette search API remains authenticated (`/api/command-search`).

## Guardrails

- Do not add user/job/account data to `/search` context.
- Keep tool destinations/auth gates unchanged.
- Recommended follow-up: add an explicit anonymous-access regression test for `/search` (catalog-only, no private data) in the normal test suite.
- If product policy later requires workspace-only catalog access, apply smallest change: add `@login_required` to `main.search` and update nav/expectations together.

## Residual risk

Low. Public catalog is intentional-compatible and non-sensitive; main risk is future template/context drift exposing private data. Mitigate with regression test.