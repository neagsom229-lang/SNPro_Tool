# V3 Phase 2.7 — Accessibility Remediation, Visual Refinement, and Dashboard Acceptance Preparation

Date: 2027-01-01
Branch: `feature/snpro-v3-workspace`
HEAD: `dcf45a051630e527c52cb0a4603c001929eacbea` (unchanged)
Mode: evidence-first QA + one minimal confirmed-defect fix

## 1. Repository safety

- Git: 46 modified, 75 untracked before Phase 2.7 evidence artifacts; plus `app/static/js/sidebar.js` modified by this phase (minimal a11y fix, documented below). No destructive git commands. No existing reports/screenshots overwritten.
- New evidence only: `qa-screenshots/v3/dashboard-phase-2-7/` and this report.

## 2. Notification investigation

Source: `app/auth/routes.py` line 244-245 flashes `"Welcome back, {user.username}!"` on successful login (real auth path). `app/static/js/toasts.js` converts `#flashSource` flashes into `.snpro-toast` (top-right), auto-dismisses after 5000ms, supports close button, uses `role="status"`.

Isolated Playwright evidence (`qa-screenshots/v3/dashboard-phase-2-7/notification_and_hero_report.json`, `notification-after-login.png`, `notification-after-dismiss.png`, temp SQLite before `create_app()`, engine verified inside tmp):
- Appears after login only: **PASS** (1 toast, "Welcome back, pop_user!", role=status).
- Auto-dismiss: **PASS** (0 toasts after 5.5s).
- Close button: **PASS** (0 after dismiss click).
- Does not repeat on ordinary reload/navigation: **PASS** (0 after dashboard reload).
- Obscures top navigation: **NOT CONFIRMED** (toast overlap selector returned null; screenshot shows toast in top-right stack, separate from nav controls). No reproducible obstruction defect.
- Announcement semantics: role=status present; full screen-reader announcement not tested.

**Conclusion:** Expected behavior, not a defect. No code change.

## 3. Mobile hero and content discovery

Isolated measurements (`notification_and_hero_report.json`, screenshots `mobile-hero-390x844.png`, `mobile-hero-375x812.png`, `mobile-hero-320x720.png`):

| Viewport | Hero h | CTA bottom | Metrics top | Catalog top | Scroll height |
|---|---:|---:|---:|---:|---:|
| 390x844 | 678px | 513px | 860px | 1516px | 6252px |
| 375x812 | 668px | 514px | 850px | 1506px | 6281px |
| 320x720 | 659px | 540px | 840px | 1497px | 6394px |

Findings:
- Primary CTA remains visible above the fold (bottom ~513-540px within 720-844px viewport). **PASS**.
- Hero is tall due to illustration+copy; metrics/catalog require scroll. This is a usability tradeoff but not a measured functional/accessibility failure.
- No overlap/clipping observed in measured boxes. Text wraps within bounds.
- Recommendation: **no speculative redesign**. If desired later, reduce mobile hero illustration height/padding by a small amount after visual review.

## 4. Genuine 200% text resizing

**200_PERCENT_TEXT_RESIZE_NOT_TESTED**. No real browser UI zoom/text-resize control available in headless Playwright runtime. No CSS transform/DPR/screenshot scaling used.

Manual procedure (required):
1. Open dashboard logged-in in real Chrome/Edge.
2. Set browser zoom to 200% (Ctrl + +).
3. Verify no clipped labels/overlap/lost controls at 1440/1280/390 widths.
4. Check search, category filters, catalog disclosure, active jobs, recent activity, quick start.

## 5. Mobile navigation keyboard

Defect reproduced (before fix): opening drawer by Enter set `aria-expanded=true`, but focus did not move into sidebar links (tab sequence went to topbar/page links; no `inSidebar` focused). Escape closed drawer but focus did not return to toggle. Evidence: `qa-screenshots/v3/dashboard-phase-2-7/mobile_nav_keyboard.json` (pre-fix run).

Minimal fix (evidence-supported): `app/static/js/sidebar.js`
- On mobile drawer open, move focus to first visible focusable inside sidebar.
- On Escape, close only when drawer is open.
- On close of an open mobile drawer, return focus to `#sidebarToggle`.

Post-fix retest (isolated Playwright, temp SQLite): `expanded_after_enter=true`, focus after open = `#sidebarToggle` (inside sidebar), Escape closes (`expanded_after_escape=false`) and returns focus to `#sidebarToggle`, keyboard navigation can reach `/tools/active` and activate it. **PASS for tested flow** (focus enters sidebar; Escape closes; focus returns; destination reachable/activates). Remaining: full tab order inside drawer still worth manual screen-reader/keyboard walkthrough.

## 6. Account-menu keyboard

Phase 2.6/2.7 automated evidence (isolated): dropdown trigger exists (`data-bs-toggle="dropdown"`). Enter opens menu, Escape closes, Profile/Settings keyboard navigation reached real routes (`/profile`, `/settings`). Focus return after Escape not fully proven in every case. Outside-click not tested. **PARTIAL**.

## 7. Contrast coverage

Artifacts: `qa-screenshots/v3/dashboard-phase-2-6/contrast_inventory.json`, `qa-screenshots/v3/dashboard-phase-2-7/contrast_inventory.json` (summary). Sampled light/dark text pairs passed AA (hero, metrics, catalog, buttons, quick start, panel hints). Incomplete: sidebar active/inactive default+active sampled selectors mismatched in one run; status pills/focus indicator non-text contrast/icon-only controls not fully enumerated. **PARTIAL** (no sampled failures; incomplete coverage).

## 8. Focus obscuration

Desktop sample: focused controls (toggle etc.) were top element at focus point in Phase 2.6 sample; no obscuration observed for tested control. Mobile drawer focus behavior improved by fix. Full-page/sticky/fixed obscuration not exhaustively proven. **PARTIAL**.

## 9. Target sizes

Sampled: theme toggle 44x44, sidebar toggle 44x44, catalog disclosure 140x44, category buttons h44, accent button h44, catalog cards large. Not fully measured: all sidebar links/dropdown items/mobile links/icon controls. WCAG 2.5.8 exceptions not fully adjudicated. **PARTIAL**.

## 10. Screen reader

**SCREEN_READER_TEST_NOT_AVAILABLE**. No NVDA/JAWS/Narrator/VoiceOver automation in runtime.

## 11. Confirmed fixes

| Defect | Evidence | Fix | Retest |
|---|---|---|---|
| Mobile drawer opened but keyboard focus did not move into drawer; Escape did not return focus to toggle (P2) | `mobile_nav_keyboard.json` pre-fix tab sequence showed focus on topbar/page links after open; focus after Escape not toggle | `app/static/js/sidebar.js` minimal focus management (focus first visible focusable in drawer on open; Escape only when drawer open; return focus to toggle on mobile close) | Post-fix: focus enters sidebar, Escape closes + returns focus to toggle, keyboard nav to Active Jobs works |

No speculative CSS redesign applied.

## 12. Browser regression

- Phase 2.7 isolated runs: 0 console/page/request/bad-response errors observed.
- Existing Tier A baseline before this phase: 187 passed, 2 skipped, 0 failed (Phase 2.4). Sidebar.js is a static JS file not covered by Python Tier A; no Python source changed in this phase.

## 13. Remaining limitations

- 200% text resize not genuinely tested.
- Screen reader not available.
- Full contrast inventory incomplete (sidebar active/inactive/status pills/focus ring/icon-only).
- Account menu focus-return/outside-click not fully proven.
- Full focus-obscuration traversal incomplete.
- Mobile hero tall but CTA visible; no redesign performed.
- Visual inspection of screenshots requires human review (contact sheets remain in `qa-screenshots/v3/dashboard-phase-2-4/`).

## 14. Recommended Phase 2.8 acceptance work

1. Human 200% zoom test (real browser) with screenshots.
2. Manual keyboard-only pass: mobile drawer, account menu, command palette, catalog, tool cards.
3. NVDA/VoiceOver spot check if available (landmarks, headings, disclosure, status pills).
4. Contrast spot-check sidebar active/inactive + status pills with DevTools.
5. Decide whether mobile hero needs small spacing reduction after human visual review.

## Final decision

**PARTIAL** — confirmed mobile-nav keyboard focus defect was reproduced and minimally fixed with retest evidence; other gaps remain (200% resize, screen reader, full contrast/focus/menu coverage). No WCAG 2.2 conformance claimed. No original-reference match claimed.
