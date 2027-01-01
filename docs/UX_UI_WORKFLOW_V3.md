# SNPro UX/UI Workflow V3

## Status
V3 is a continuation on top of the V2 release line (`feature/uxui-redesign`, V2 marker `37b664f` preserved; V3 work on `feature/snpro-v3-workspace` based on `dcf45a0`).

## Design direction
- Premium media-processing workspace (SaaS-style), not a marketing mockup.
- Navy sidebar + light workspace + restrained shadows + amber primary actions + blue informational accents.
- Same system across dashboard, tools, jobs, history, profile/settings/admin, and search.
- No fake metrics, no fake "Pro/24/7/cloud" claims, no fabricated job data.

## Navigation (app shell)
- WORKSPACE: Overview, All Tools
- ACTIVITY: Active Jobs, Job History
- ACCOUNT: Profile, Settings
- ADMIN (role-gated): Dashboard, Users, Jobs, System Info
- Global command palette (Ctrl/Cmd+K): searches tools/pages/admin destinations and (when query provided) the current user's jobs.

## Dashboard (Overview)
- Welcome hero with real signed-in username and local SVG illustration.
- Real metric cards (links to relevant destinations):
  - Available Tools = count of registered tools in `TOOLS`.
  - Completed Today = successful jobs where `updated_at` falls in current UTC day (`[day_start, day_end)` UTC, naive UTC DB convention). Label shown as "Completed today (UTC)".
  - Active Jobs = pending/running/cancelling jobs for current user.
  - Needs Attention = failed jobs for current user.
- Tool catalog: search + category filters + all registered tools visible; cards show name/category/description/input/output and single "Open tool" CTA.
- Active jobs panel: real recent active jobs with status/progress/track link.
- Recent activity: real recent completed/failed/cancelled jobs.
- Quick start: shown only when user has no jobs.

## Tool workflow (preserved)
All tool pages keep the 6-stage flow:
1. Understand
2. Provide Input
3. Configure
4. Review and Submit
5. Process
6. Results

The shared `tools/_tool_layout.html` remains the foundation; tool-specific inputs/options are preserved by per-tool templates/routes.

## Active Jobs / History
- `/tools/active`: real user-scoped jobs with filters (active/attention/completed/all), real counts, track/result links.
- `/tools/history`: real paginated history with status/tool/search filters and delete/cancel behavior as supported by backend.

## Job state behavior
- States used by backend/UI: pending, running, cancelling, success, failure, cancelled.
- Job detail uses real SSE (`/tools/job/<id>/events`) with JSON fallback (`/status.json`), reconnection handling, duplicate/status-less frame handling, and stale-state guards.
- Progress/stage shown only from real backend fields; no fake ETA.

## Security/behavior notes
- Command search endpoint (`/api/command-search`) is login-required, query-length capped, returns only current-user jobs, and admin destinations only for admins.
- Dashboard metrics/active jobs/history are user-scoped.
- CSP: progress bar widths rendered via nonce’d `<style>` blocks (no inline style attributes).

## Responsive/accessibility
- Responsive layouts for desktop/tablet/mobile.
- Existing 44px-target preference preserved for key controls.
- Semantic labels/roles/live regions retained in shell, palette, job status, and forms.
- Reduced-motion support retained.

## Validation (actual)
- `pytest -q`: 174 passed, 2 skipped, 0 failed, 0 errors (172.21s) after V3 fixes.
- `ruff check .`: pass.
- `python -c "from app import create_app; app=create_app(); print('ok')"`: pass.
- Targeted regression fixes revalidated: monolith split snapshot, untracked-files test allowlist, combine-pdf reorder Playwright regression, Playwright smoke CSP issue.

## Known limitations
- "Completed today" is intentionally UTC-labeled; no per-user timezone preference is stored.
- Full Playwright V3 screenshot audit and full 16-tool real execution matrix require environment/browser/dependency availability (Redis/Celery/workers/models/external APIs) and were not fully executed in this pass.
- Some pytest warnings remain from third-party dependencies (moviepy/imageio deprecation, speech_recognition aifc shim) outside project-owned code.
