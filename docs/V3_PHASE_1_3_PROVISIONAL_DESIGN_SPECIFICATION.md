# V3 Phase 1.3 — Provisional Premium Workspace UX/UI Design Specification

Status: **PROVISIONAL** (implementation-ready planning document).
Date: 2027-01-01
Branch: `feature/snpro-v3-workspace`
HEAD: `dcf45a051630e527c52cb0a4603c001929eacbea`

## 0. Authority and limitation

- This spec is based on **existing V3 code/architecture evidence** plus the **written product design requirements** in this phase. [EXISTING/REQUIRED]
- The original user-supplied dashboard reference image was **not recovered/inspected**. No visual match is claimed. [EXISTING]
- Do not treat any color/spacing/proportion here as “observed from the original reference image.” Exact reference properties remain **UNKNOWN**. [UNKNOWN]
- If the original reference becomes available later, compare and adjust visually; preserve real functionality. [REQUIRED]

## 1. Repository safety (captured)

- `git status --short`: 46 modified, 17 untracked (current). [EXISTING]
- Modified (46): `app/__init__.py`, `app/main/routes.py`, `app/tools/routes.py`, `app/static/css/pages/dashboard.css`, `app/static/css/redesign.css`, `app/static/css/tokens.css`, `app/static/css/workflow.css`, `app/static/js/dashboard-filter.js`, `app/templates/base.html`, `app/templates/main/dashboard.html`, other V3 templates, tests, pytest/url-map snapshots. [EXISTING]
- Untracked (17): `app/static/js/command-palette.js`, `app/templates/tools/active_jobs.html`, V3/Phase reports (`docs/V3_*`, `docs/UX_UI_WORKFLOW_V3.md`), `tests/conftest.py`, `tests/isolated_app.py`, `tests/test_isolated_factory.py`, `tests/test_v3_security.py`. [EXISTING]
- Reconciliation: previous historical count (46 modified/14 untracked) increased by Phase 1/1.1/1.2/1.2A/1.2B report artifacts; no V3 work removed. [EXISTING]
- No destructive git commands used. No code changes in this phase. [REQUIRED]

## 2. Design principles (provisional)

| Principle | Spec | Label |
|---|---|---|
| Product feel | Premium multimedia SaaS workspace; professional, modern, clear, consistent, responsive, polished, functional. | REQUIRED |
| Visual direction | Deep navy workspace nav, balanced blue accents, warm amber highlights, clean neutral surfaces, strong type hierarchy, subtle borders/shadows, disciplined rounded cards, consistent iconography, high-quality light/dark. | REQUIRED |
| Restraint | No overused gradients/shadows/oversized headings/decorative clutter. | REQUIRED |
| Unity | One product system across dashboard, tool pages, jobs, auth, admin, settings. | REQUIRED |
| Truthfulness | No invented services/capabilities/guarantees/subscription benefits/fake progress. | REQUIRED |

## 3. Component contract

### A. Application shell
- Structure: left sidebar + top bar + main content + footer (existing). [EXISTING]
- Sidebar width strategy: fixed desktop width (current V3 shell ~280px class/layout), collapsible/overlay on small screens; content uses remaining width with max content container (`--page-max`/container vars) and consistent page padding. [EXISTING/PROPOSED]
- Active nav state: visible background/border/text accent, icon+label alignment, keyboard focus ring; current route/section highlighted. [EXISTING/REQUIRED]
- Mobile behavior: sidebar becomes off-canvas/drawer toggled by header button; backdrop/close behavior; no content trap. [EXISTING/REQUIRED]
- Top nav: search/command trigger, theme toggle, user menu/auth actions. [EXISTING]
- Main spacing: consistent vertical rhythm (section gaps 16–24px desktop, 12–16px mobile), card padding 16–24px. [PROPOSED]

### B. Sidebar
Required groups (preserve routes): [EXISTING/REQUIRED]
- Brand: SNPro mark + name -> `main.index`.
- WORKSPACE: Overview (`main.dashboard` when auth else home), All Tools (`dashboard#all-tools` or home#all-tools), Active Jobs (`tools.active_jobs`, auth), Job History (`tools.history`, auth).
- ACCOUNT (auth): Profile (`main.profile`), Settings (`main.settings`).
- ADMIN (admin only): Dashboard/Users/Jobs/System Info (`admin.*`). [EXISTING]
- Footer: account avatar/name/workspace label + Sign out (`auth.logout`); unauth shows sign-in CTA only. [EXISTING]
- No fake upgrade CTA unless real product route exists. [REQUIRED]

### C. Top navigation
- Global search trigger opens command palette (`#commandPaletteTrigger`, dialog `#commandPalette`). [EXISTING]
- Ctrl+K shortcut supported by `command-palette.js`. [EXISTING]
- Theme control toggles `data-theme` and persists `snpro-theme` localStorage. [EXISTING]
- User account menu: Profile, Settings, Sign out (real routes). [EXISTING]
- No decorative controls; every control must have action. [REQUIRED]

### D. Welcome hero
- User-specific greeting: “Welcome back, {{ current_user.username }}”. [EXISTING]
- Accurate description: private workspace for video/audio/image/document processing; real progress/results. [EXISTING/REQUIRED]
- Primary CTA: Explore Tools -> `#all-tools`. [EXISTING]
- Secondary CTA: Active jobs -> `tools.active_jobs`. [EXISTING]
- Visual illustration: restrained SVG/artwork that does not imply fake AI/cloud guarantees. [EXISTING/PROPOSED]
- Hierarchy: eyebrow, H1, supporting copy, actions, trust/meta row. [EXISTING]

### E. Dashboard statistics
Cards (real metrics only): [EXISTING/REQUIRED]
1. **Available Tools** — `metrics.available_tools` = `len(TOOLS)` from real registry.
2. **Completed Today** — `metrics.completed_today` = user-owned `Job.status=='success'` with `updated_at` in current UTC day (label “Completed today (UTC)”). [EXISTING]
3. **Active Jobs** — `metrics.active_jobs` = count of user jobs in `pending/running/cancelling`.
4. **Needs Attention** — `metrics.needs_attention` = user jobs with `failure`.

Rules: keep definitions/backend logic unchanged for cosmetic redesign; labels/tooltips may clarify but not alter meaning. [REQUIRED]

### F. Tool catalog
- Source: real `TOOLS` registry from `app/main/routes.py` (16 tools). No second hardcoded registry. [EXISTING/REQUIRED]
- Controls: search input (`#toolSearch`), category buttons (`all/video/audio/image/document`). [EXISTING]
- Card content: icon, name, short accurate description, category, Start/Open action. [EXISTING]
- Action: links to `url_for('tools.tool_page', slug=tool.slug)` (real 16 routes verified). [EXISTING]
- “View all tools” behavior: catalog section is the full catalog; `#all-tools` anchor and visible count are sufficient. Avoid fake secondary page unless implemented. [PROPOSED]
- Responsive grid: 4/3/2/1 columns by breakpoint; no horizontal overflow. [PROPOSED]

### G. Active Jobs
- Data: real user-scoped jobs (`pending/running/cancelling`) from dashboard route; active-jobs page for full list. [EXISTING]
- States: queued/pending, running, cancelling, completed/success, failed, cancelled (display where applicable). [EXISTING/REQUIRED]
- Progress: show genuine `job.progress`/message only when present; never fabricate. [REQUIRED]
- Actions: View/Track -> `tools.job_view`; cancel/delete only where existing routes/support exist. [EXISTING]
- Empty state: clear message + CTA to explore tools. [EXISTING/REQUIRED]

### H. Recent Activity
- Data: real user-scoped recent jobs (`recent_jobs`/recent completed-failed-cancelled). [EXISTING]
- Ordering: reverse chronological (created/updated as currently implemented). [EXISTING]
- Navigation: item links to job view; “View history” to `tools.history`. [EXISTING]
- Empty state: no fake activity. [REQUIRED]

### I. Quick Start
- Real workflow: Choose Tool -> Upload Files -> Get Results. [REQUIRED]
- Step 1 links to `#all-tools`/catalog. [EXISTING]
- Step 2 occurs on real tool input pages (upload form). [EXISTING]
- Step 3 occurs on real job/result/download pages. [EXISTING]
- No invented steps/services. [REQUIRED]

## 4. Design system audit / provisional tokens

### Existing sources (audit)
- `app/static/css/tokens.css`: brand/nav/status/token foundation, light/dark variables, Bootstrap bridge. [EXISTING]
- `app/static/css/redesign.css`: V2/V3 shell and component styling. [EXISTING]
- `app/static/css/workflow.css`: shared workflow/tool step styling. [EXISTING]
- `app/static/css/pages/dashboard.css`: dashboard-specific layout/components. [EXISTING]
- Load order (base.html): Bootstrap CSS -> tokens.css -> components.css -> style.css -> redesign.css (+ page CSS in templates). [EXISTING]

### Proposed shared token spec (reuse-first)

| Token area | Provisional spec | Label |
|---|---|---|
| Brand/surface | Keep existing navy/amber/sand tokens (`--bg/surface/surface-2/border/text/text-dim/accent/accent-strong/accent-subtle`). | EXISTING |
| Nav | Keep `--nav-*` deep navy tokens as primary shell identity in both themes. | EXISTING |
| Semantic status | Keep `--status-*` and text-safe `--ok/bad/warn/muted/danger-text`. | EXISTING |
| Typography | Use existing sans stack; scale: 12/14/16/18/20/28/40(clamp) for dashboard; line-height 1.2 headings, 1.6 body. | PROPOSED |
| Spacing | 4/8/12/16/24/32/48px rhythm (`--space-*` / `--sp-*` aliases). | EXISTING/PROPOSED |
| Radius | Reuse 6/10/14/20/999px (`--radius-*`/`--r-*`). Cards 14–20px, pills 999px. | EXISTING |
| Borders/shadows | 1px subtle borders; elevation limited to `--shadow-sm/md` / `--elev-1/2`. | EXISTING/PROPOSED |
| Controls | Min 44px touch target for primary controls on mobile; input/button height 40–44px. | PROPOSED/REQUIRED |
| Icons | Bootstrap Icons, 16–20px UI, 24px feature cards, decorative icons `aria-hidden`. | EXISTING/PROPOSED |
| Breakpoints | 1440/1280/1200/1024/768/390/375/320 targets; CSS breakpoints tuned to content (not device-only). | REQUIRED/PROPOSED |

### Override/conflict notes
- Risk: global `style.css` + `components.css` + `redesign.css` + page CSS can conflict. [EXISTING]
- Rule: add tokens/aliases in `tokens.css`; prefer page-scoped/dashboard selectors in `pages/dashboard.css`; minimize global selector changes; avoid duplicate component systems. [PROPOSED]

## 5. Responsive requirements

| Viewport | Layout behavior | Label |
|---|---|---|
| 1440x900 | Full shell: sidebar visible, hero 2-col, 4 metric cards, catalog multi-column, activity/jobs panels side-by-side where space allows. | PROPOSED |
| 1280x800 | Same as desktop with tighter spacing; no clipped nav/content. | PROPOSED |
| 1200x630 | Compact desktop; hero may stack secondary visual below/after text if needed; cards wrap cleanly. | PROPOSED |
| 1024x768 | Sidebar collapsible/off-canvas or narrow; metric cards 2x2; catalog 2-3 cols. | PROPOSED |
| 768x1024 | Drawer nav; single-column hero; metrics 2x2 or 1-col; jobs/activity stacked. | PROPOSED |
| 390x844 | Mobile drawer; 1-col cards; touch targets >=44px; no horizontal scroll. | REQUIRED/PROPOSED |
| 375x812 | Same as mobile; verify command trigger/search/filter controls fit. | REQUIRED/PROPOSED |
| 320x720 | Minimum supported reflow; no 2D horizontal scrolling except data tables with contained scroll. | REQUIRED/PROPOSED |

Behavior specifics: [REQUIRED/PROPOSED]
- Sidebar -> drawer below desktop breakpoint; visible focus and Escape/close behavior preserved.
- Metric cards grid: 4 -> 2 -> 1.
- Tool catalog grid: auto-fit minmax cards, 1 col at narrow widths.
- Active Jobs/Recent Activity/Quick Start stack vertically on mobile.
- Search/filters wrap; buttons remain reachable.
- No fixed widths causing overflow; long filenames/status text wrap/truncate safely.

## 6. Accessibility requirements

- Semantic landmarks/headings (`header/nav/main/footer`, one H1 on dashboard). [EXISTING/REQUIRED]
- Keyboard operable sidebar toggle, command palette, theme toggle, filters, cards/links, menus. [EXISTING/REQUIRED]
- Visible focus styles; focus not obscured by sticky header/drawer. [REQUIRED]
- Accessible names/labels for icon buttons, search, filters, menus, dialogs. [EXISTING/REQUIRED]
- Form labels/instructions/errors associated. [REQUIRED]
- Contrast meets WCAG AA intent for text/UI (verify). [REQUIRED]
- 200% text resize / 320px reflow checks. [REQUIRED]
- Status not color-only (icon/text labels). [EXISTING/REQUIRED]
- Empty/loading/error states announced where dynamic (`aria-live` used for toasts; evaluate jobs/status areas). [EXISTING/UNKNOWN]
- No WCAG conformance claim without testing. [REQUIRED]

## 7. Real functionality contract (component -> backend/source)

| Component | Source of truth | Must preserve |
|---|---|---|
| Dashboard metrics | `app/main/routes.py` `_dashboard_metrics()` / `dashboard()` | Real user-scoped counts/UTC label |
| Tool catalog | `app/main/routes.py` `TOOLS` | 16 real tools, slugs, categories, descriptions |
| Tool launch | `tools.tool_page` + `app/tools/routes.py` | Real routes, no fake tools |
| Search/filter UI | `app/static/js/dashboard-filter.js` | Client-side filter over real rendered cards |
| Command palette | `app/static/js/command-palette.js`, `/api/command-search` | Real search results/navigation |
| Active Jobs/History | `tools.active_jobs`, `tools.history`, `Job` | User-owned jobs, real states/progress |
| Job lifecycle | `/tools/job/<id>*` routes, SSE/events/status/download/cancel/delete | Auth, ownership, CSRF, SSE, result retrieval |
| Auth/profile/settings | auth routes + `main.profile/settings` | Session/CSRF/ownership |
| Theme | base inline script + `theme.js` localStorage | Persistence and no FOUC regression |

No mocked production behavior/fake stats/fake progress/decorative-only actions. [REQUIRED]

## 8. Known uncertainties

- Original reference image unavailable; exact visual match unknown. [UNKNOWN]
- Some global CSS override interactions remain risky until implementation-time browser QA. [UNKNOWN]
- “View All Tools” secondary destination not separately implemented; anchor/catalog currently real. [EXISTING/UNKNOWN]
- Full WCAG 2.2 AA not yet verified. [UNKNOWN]

## 9. Missing original-reference limitation

This specification is **provisional**. It intentionally uses current app evidence and written requirements to move implementation forward safely. Exact original-reference comparison is unavailable until the original image is provided and visually inspected by an image-capable reviewer. [REQUIRED]
