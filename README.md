# SNPro System

SNPro is a Flask-based media toolkit that gives users one private workspace for video, audio, image, and document jobs. It combines synchronous tools (instant results) with background Celery jobs (queued processing, progress tracking, downloadable outputs).

> **RC status:** this document describes the release-candidate workflow. Production release remains **NO-GO** until full 16-tool end-to-end validation, queue/worker validation, and original-environment recovery are completed.

---

## Table of Contents
- [Product Overview](#product-overview)
- [16-Tool Catalog](#16-tool-catalog)
- [Design & UX Architecture](#design--ux-architecture)
- [UI Animation & Motion System](#ui-animation--motion-system)
- [System Architecture](#system-architecture)
- [Core Workflows](#core-workflows)
- [Automation & CI/CD Workflow](#automation--cicd-workflow)
- [Project Structure](#project-structure)
- [Local Development (Windows)](#local-development-windows)
- [Supabase & Hosted Postgres](#supabase--hosted-postgres-optional)
- [Environment Variables](#environment-variables)
- [Quality & Verification](#quality--verification)
- [Security, Performance & Reliability](#security-performance--reliability)
- [Known RC Constraints](#known-rc-constraints)
- [Roadmap to Production-Ready](#roadmap-to-production-ready)

## Product Overview

SNPro provides a single, account-based workspace for common media/document operations:

- **One login, many tools:** video/audio/image/document utilities in one UI.
- **Private by default:** per-user storage isolation.
- **Async where needed:** heavy jobs run in Celery workers with job status tracking.
- **Operational safety:** migration-first DB startup, health/readiness endpoints, broker isolation guard.

## 16-Tool Catalog

| Tool | Slug | Mode | Notes |
|---|---|---|---|
| Video Downloader | `video-downloader` | Async | yt-dlp download/conversion |
| Speech to Text | `speech-to-text` | Async | Whisper/ASR flow |
| Video to Frames | `video-to-frames` | Async | Frame extraction |
| PDF to Word | `pdf-to-word` | Async | Document conversion |
| Images to Video | `images-to-video` | Async | Slideshow/video build |
| QR Code Generator | `qr-code` | Sync | Instant PNG result |
| Text to Speech | `text-to-speech` | Sync/Async options | TTS output |
| AI Background Remover | `background-remover` | Async | AI segmentation |
| AI Background Replacer | `background-replacer` | Async | AI compositing |
| Photo Repair | `photo-repair` | Async | Restoration/enhancement |
| Remove / Replace Audio | `audio-remover` | Async | Audio strip/replace |
| Video Enhancer | `video-enhancer` | Async | Enhance/upscale options |
| Speech Translator | `speech-translator` | Async | Transcribe + translate + TTS |
| Combine to PDF | `combine-pdf` | Async/Sync | Merge documents/images |
| Video Speech Translator | `video-speech-translator` | Async | Video speech translation pipeline |
| Auto-Edit Video | `auto-edit-video` | Async | Automated editing pipeline |

## Design & UX Architecture

### Design goals
- **Simple first-run experience:** clear CTA and `upload → process → download` flow.
- **Trust & clarity:** private-per-account messaging, visible job status, honest errors.
- **Modern product feel:** navy/amber identity, soft surfaces, strong hierarchy, responsive cards.
- **Low-friction workflow:** dashboard quick actions, searchable tool catalog, consistent tool layout.

### UI layout (designer structure)
```text
┌──────────────────────────────────────────────────────────────────────┐
│ App Shell (base.html)                                                │
│ ┌──────────────────────────────────────────────────────────────────┐ │
│ │ Sidebar      │ Top context / page content                        │ │
│ │ - Brand      │ ┌────────────────────────────────────────────────┐ │ │
│ │ - Nav        │ │ Page Header / Hero / Welcome Card              │ │ │
│ │ - Tools      │ ├────────────────────────────────────────────────┤ │ │
│ │ - Account    │ │ Main Work Area                                 │ │ │
│ │              │ │ - Tool cards / forms / stats / tables          │ │ │
│ │              │ ├────────────────────────────────────────────────┤ │ │
│ │              │ │ Result / Status / History / CTA                │ │ │
│ │              │ └────────────────────────────────────────────────┘ │ │
│ └──────────────────────────────────────────────────────────────────┘ │
│ Footer: product/legal/status links                                   │
└──────────────────────────────────────────────────────────────────────┘
```

### UI structure (templates)
```text
app/templates/
  base.html                  # App shell: nav, theme, flash messages, footer
  main/landing.html          # Marketing entry: hero, workflow, value props, catalog, CTA
  main/dashboard.html        # Workspace: welcome, stats, frequent tools, search/filter, jobs
  auth/*.html                # Split auth layout: value panel + form
  tools/_tool_layout.html    # Shared tool frame (title/icon/form/how-it-works/limits)
  tools/*.html               # Tool-specific forms
  tools/job_status.html      # Job progress/result state
  tools/history.html         # Job history table/actions
  admin/*.html               # Admin views
```

### Visual system
```text
app/static/css/
  tokens.css      # design tokens (colors, spacing, radii, shadows, dark/light)
  style.css       # base components/layout
  redesign.css    # premium polish layer (hero/cards/forms/tool workspace/job UI)
  components.css  # shared component styles
  pages/*.css     # page-specific styles
```

## UI Animation & Motion System

### Principles
- **Purposeful motion:** animation communicates state, not decoration.
- **Fast & calm:** short durations, ease-out transitions, no blocking animations.
- **Accessible:** respect `prefers-reduced-motion`; provide non-animated fallback.
- **Performance-safe:** animate transform/opacity; avoid layout-thrashing properties.

### Motion tokens (recommended)
| Token | Value | Use |
|---|---:|---|
| `--motion-fast` | 120ms | hover/focus micro-feedback |
| `--motion-base` | 220ms | card/button/state transitions |
| `--motion-slow` | 360ms | page section reveal |
| `--ease-standard` | `cubic-bezier(.2,.8,.2,1)` | general UI |
| `--ease-emphasis` | `cubic-bezier(.2,0,0,1)` | entry emphasis |

### Animation map
```text
Landing hero        -> fade/slide-in on load (staggered)
Tool cards          -> hover lift + shadow + icon accent
Buttons/inputs      -> focus ring + color transition
Auth panels         -> subtle panel reveal
Dashboard stats     -> count/value reveal (when visible)
Job status          -> progress bar/state color transitions
Job running         -> spinner/pulse indicator (reduced-motion safe)
Alerts/toasts       -> fade in/out
Page sections       -> scroll reveal (optional)
```

### Animation flow
```mermaid
flowchart LR
  A[User Action] --> B{State change?}
  B -->|Hover/Focus| C[Micro interaction 120-220ms]
  B -->|Submit job| D[Button loading + progress state]
  D --> E[Job queued/running animation]
  E --> F{Complete?}
  F -->|Success| G[Success reveal + download CTA]
  F -->|Fail/Cancel| H[Error/cancel state transition]
  B -->|Page load| I[Staggered section reveal]
```

## System Architecture

### High-level components
```mermaid
flowchart TB
  U[User Browser] -->|HTTP| W[Flask Web App]
  W -->|Auth/Pages/Tool Routes| T[Templates + Static Assets]
  W -->|ORM| DB[(SQLite/Postgres)]
  W -->|enqueue task| R[(Redis Broker)]
  R --> C1[Celery Worker: light]
  R --> C2[Celery Worker: heavy]
  R --> C3[Celery Worker: whisper]
  C1 --> DB
  C2 --> DB
  C3 --> DB
  C1 --> S[(Storage: uploads/outputs)]
  C2 --> S
  C3 --> S
  W --> S
  W --> H[/healthz / readyz/]
```

### Runtime model
- **Web process (Flask/Gunicorn):** auth, validation, uploads, DB writes, task dispatch, status/download endpoints.
- **Workers (Celery):** run heavy/AI/media tasks; update job status/progress/result.
- **Redis:** broker/result backend (isolated per environment/DB index).
- **Storage:** per-user uploads/outputs/temp; cleanup/retention tasks.
- **DB migrations (Alembic):** authoritative schema management.

## Core Workflows

### User workflow (end-to-end)
```mermaid
flowchart LR
  A[Landing] --> B[Register/Login]
  B --> C[Dashboard]
  C --> D[Select Tool]
  D --> E[Upload/Input + Validate]
  E --> F{Sync or Async?}
  F -->|Sync| G[Result Ready]
  F -->|Async| H[Queued/Running Job]
  H --> I[Job Status Page]
  I --> G
  G --> J[Download Result]
  G --> K[History / Re-run / Delete]
```

### Async job processing flow
```mermaid
sequenceDiagram
  participant U as User
  participant W as Flask Web
  participant DB as DB
  participant R as Redis
  participant C as Celery Worker
  participant S as Storage

  U->>W: Submit tool form/file
  W->>W: Validate input + preflight
  W->>DB: Create Job (pending)
  W->>R: Enqueue task
  W-->>U: Redirect to Job Status
  C->>R: Consume task
  C->>DB: Mark running/progress
  C->>S: Write output
  C->>DB: Mark success/failure/cancelled
  U->>W: Poll/SSE status
  W->>DB: Read job state
  W-->>U: Progress/result
  U->>W: Download result
  W->>S: Stream file
```

## Automation & CI/CD Workflow

### Developer automation (best flow)
```mermaid
flowchart LR
  A[Create branch/worktree] --> B[Code + local tests]
  B --> C[Ruff lint]
  C --> D[Pytest]
  D --> E[Alembic migration check]
  E --> F[Isolated E2E smoke]
  F --> G[PR/Review]
  G --> H[CI gates pass]
  H --> I[Merge/Deploy]
```

### CI quality gates (recommended)
1. **Lint/format check:** `ruff check .`
2. **Tests:** `pytest -q` (migration-aware fixtures)
3. **Migration gate:** `flask --app run db upgrade` on fresh DB
4. **Security checks:** dependency audit / SAST (recommended)
5. **Build smoke:** app import/startup check
6. **E2E smoke (isolated):** login + one sync tool + one async tool + job status/download
7. **Artifacts:** test report, coverage, RC manifest/hash

### Release automation (safe)
- Build image/artifact
- Run migrations before/during deploy (controlled)
- Deploy web + workers
- Run post-deploy health/readiness checks (`/healthz`, `/readyz`)
- Monitor queue depth, failures, job duration

### Suggested CI job layout
```text
ci.yml
  - lint (ruff)
  - test (pytest, isolated redis/db)
  - migration (fresh db upgrade)
  - smoke-e2e (Playwright or API smoke)
  - package (docker build)
```

## Project Structure

```text
app/
  __init__.py              # app factory, security headers, blueprint registration, migration-first guard
  auth/                    # auth routes/forms/email verification/reset
  main/                    # landing/dashboard/pages
  tools/                   # tool routes, tasks, registry/services
  admin/                   # admin views
  templates/               # Jinja UI
  static/                  # CSS/JS/assets
config.py                  # env-driven config
extensions.py              # db/login/csrf/limiter/celery/migrate
models.py                  # User, Job
migrations/                # Alembic env + versions
run.py                     # local Flask entry
celery_worker.py           # worker entry
Dockerfile / docker-compose.yml / Caddyfile
```

## Local Development (Windows)

### 1) Prerequisites
- Python 3.10+ (venv recommended)
- Redis running locally (or Docker)
- FFmpeg on PATH (for media tools)
- Optional AI/tool dependencies depending on tools used

### 2) Configure environment
Copy `.env.example` to `.env` and set at minimum:
- `FLASK_SECRET_KEY`
- `DATABASE_URL` (or default SQLite)
- `CELERY_BROKER_URL` / `CELERY_RESULT_BACKEND`
- `MAIL_*` for real email delivery

### 3) Install dependencies
```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 4) Run migrations (required)
```powershell
.\venv\Scripts\python.exe -m flask --app run db upgrade
```

### 5) Run web app
```powershell
.\venv\Scripts\python.exe run.py
```

### 6) Run workers (separate terminal)
```powershell
.\venv\Scripts\python.exe -m celery -A celery_worker.celery worker --loglevel=info -P solo -Q light,heavy,whisper
```

> Use isolated Redis DBs for dev/test. Do not point test workers at shared/prod Redis DBs.

## Supabase & Hosted Postgres (optional)

Supabase is used here as **managed PostgreSQL for the app database**. SNPro keeps its own Flask-Login auth and local `storage/`, so Supabase Auth/Storage are not part of the current flow.

Linked project: `SNPro_Tech` (`bcojbfkgngcdcskrcdak`, region `ap-northeast-1`, PostgreSQL 17).

### 1) CLI setup
```powershell
npx supabase init                                   # creates supabase/config.jsonc
npx supabase login                                  # once per machine
npx supabase link --project-ref bcojbfkgngcdcskrcdak
```

### 2) Connection string
Supabase Dashboard → **Project Settings → Database → Connection string → Session pooler** (port `5432`).

Use the **session pooler** for Flask *and* Celery workers: workers are long-lived, and transaction pooling (port `6543`) does not support all session-level features.

```dotenv
# .env  (never commit this)
DATABASE_URL=postgresql://postgres.<project-ref>:<db-password>@aws-1-ap-northeast-1.pooler.supabase.com:5432/postgres
```
URL-encode special characters in the password (`@` → `%40`, etc.).

### 3) Apply the schema
Flask-Migrate/Alembic migrations are the source of truth:
```powershell
.\venv\Scripts\python.exe -m flask --app run db upgrade
```
If the database was previously created with `db.create_all()` (tables already exist, no `alembic_version`), mark the baseline instead of re-running it:
```powershell
.\venv\Scripts\python.exe -m flask --app run db stamp 001_baseline
```

### 4) Verify
```powershell
.\venv\Scripts\python.exe -c "from app import create_app; app=create_app(); c=app.test_client(); r=c.get('/healthz'); print(r.status_code, r.get_data(as_text=True))"
```
A healthy result is HTTP 200 with `"db":"ok"` (plus ffmpeg/redis/queue status).

### 5) Local Supabase stack (optional)
Requires Docker. `npx supabase start` boots Postgres on `127.0.0.1:54322` (API on `:54321`), then:
```dotenv
DATABASE_URL=postgresql://postgres:postgres@127.0.0.1:54322/postgres
```
Stop it with `npx supabase stop`.

### Notes
- `psycopg2-binary` is the Postgres driver, pinned in `requirements.txt`.
- For non-SQLite URLs, `config.py` enables `pool_pre_ping` and `pool_recycle` so dropped Supabase pooler connections recover automatically.
- Give Celery workers the same `DATABASE_URL`, and set `FORCE_HTTPS=1` once served over HTTPS.
- `supabase/.temp/` (linked project metadata) is gitignored; commit `supabase/config.jsonc`.

## Environment Variables

| Variable | Purpose |
|---|---|
| `FLASK_SECRET_KEY` | Session/CSRF secret |
| `DATABASE_URL` | SQLAlchemy DB URI |
| `CELERY_BROKER_URL` | Celery broker |
| `CELERY_RESULT_BACKEND` | Celery result backend |
| `STORAGE_ROOT` | User upload/output root |
| `MAX_CONTENT_LENGTH_MB` | Global upload/request cap |
| `JOB_RETENTION_DAYS` | Cleanup retention |
| `MAX_ACTIVE_JOBS_PER_USER` | Per-user queue limit |
| `MAIL_SERVER/PORT/USERNAME/PASSWORD/...` | SMTP email delivery |
| `GOOGLE_CLIENT_ID/SECRET` | Google OAuth (optional) |

## Quality & Verification

```powershell
# lint
.\venv\Scripts\python.exe -m ruff check .

# focused tests
.\venv\Scripts\python.exe -m pytest tests/test_smoke.py tests/test_health_readiness.py -q

# full tests (some env-dependent tests may skip when isolated services are unavailable)
.\venv\Scripts\python.exe -m pytest -q
```

## Security, Performance & Reliability

- **Security:** CSRF protection, password hashing, login/ownership checks, per-user storage isolation, security headers, ProxyFix, rate limiting.
- **Performance:** queue separation (`light/heavy/whisper`), async processing, disk-space preflight, storage cleanup.
- **Reliability:** migration-first startup, broker isolation guard, job status tracking, idempotent cancel/delete behavior, health/readiness endpoints.

## Known RC Constraints

- Original project DB incident is unresolved (original `instance/snpro.db` damaged; original Flask still running). Do not auto-recover.
- Some tests still need migration-aware fixture refactor in RC full suite.
- Full 16-tool real E2E and heavy/whisper production-like validation are not yet fully signed off.
- Gmail delivery requires valid SMTP/App Password credentials.

## Roadmap to Production-Ready

1. Finish RC test stabilization (all non-env-gated tests green).
2. Run complete user-journey E2E (register/verify/login/upload/process/download/history/delete/errors).
3. Validate all 16 tools with real inputs/outputs and dependency matrix.
4. Validate Celery queues/workers (`light/heavy/whisper`) under isolated Redis.
5. Add CI gates (lint/tests/migrations/smoke) and release checklist.
6. Authorized original-environment recovery + controlled integration.

---
Maintained for SNPro RC engineering and validation workflow.
