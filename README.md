<div align="center">

<img src="banner.gif" alt="SNPro: one private workspace for every media job" width="100%">


<img src="docs/banner.gif" alt="SNPro: one private workspace for every media job" width="100%">


![Status](https://img.shields.io/badge/status-release%20candidate-f5a524)
![Production](https://img.shields.io/badge/production-NO--GO-d9534f)
![Tools](https://img.shields.io/badge/tools-16-2f6fed)
![Python](https://img.shields.io/badge/python-3.10%2B-3776ab)
![Flask](https://img.shields.io/badge/web-Flask-111111)
![Celery](https://img.shields.io/badge/queue-Celery%20%2B%20Redis-37814a)

[Overview](#overview) · [Tools](#tool-catalog) · [Architecture](#system-architecture) · [Workflows](#core-workflows) · [Quick Start](#quick-start-windows) · [Roadmap](#roadmap-to-production)

</div>

---

> [!WARNING]
> This document describes the **release-candidate** workflow. Production release remains **NO-GO** until full 16-tool end-to-end validation, queue/worker validation and original-environment recovery are complete.

## Overview

SNPro is a Flask-based media toolkit. It combines **synchronous tools** (instant results) with **background Celery jobs** (queued processing, progress tracking, downloadable outputs).

| | |
|---|---|
| **One login, many tools** | Video, audio, image and document utilities in one UI |
| **Private by default** | Per-user storage isolation |
| **Async where needed** | Heavy jobs run in Celery workers with status tracking |
| **Operational safety** | Migration-first DB startup, health/readiness endpoints, broker isolation guard |

```text
Upload  ──▶  Process  ──▶  Download
```

## Tool Catalog

| Platform | Tools | What it covers |
|---|---:|---|
| [Video](#video-platform) | 6 | Download, frames, slideshows, enhancement, editing, translation |
| [Audio and speech](#audio-and-speech-platform) | 4 | Transcription, voice, audio replacement, translation |
| [Image](#image-platform) | 4 | QR codes, backgrounds, photo repair |
| [Documents](#documents-platform) | 2 | Conversion and merging |

### Video Platform

<img src="video.svg" alt="Video Platform pipeline" width="100%">

Media-heavy work runs as background jobs, so you can follow progress and download when it finishes.

| Tool | You give | SNPro does | You get |
|---|---|---|---|
| Video Downloader | Video link | Downloads and converts with yt-dlp | Video file |
| Video to Frames | Video | Extracts frames | Images |
| Images to Video | Images | Builds a slideshow | Video |
| Video Enhancer | Video | Enhances or upscales | Improved video |
| Video Speech Translator | Video with speech | Runs the translation pipeline | Translated video |
| Auto-Edit Video | Video | Runs the automated edit | Edited video |

<sub>Technical reference</sub>

| Tool | Slug | Mode | Notes |
|---|---|---|---|
| Video Downloader | `video-downloader` | Async | yt-dlp download/conversion |
| Video to Frames | `video-to-frames` | Async | Frame extraction |
| Images to Video | `images-to-video` | Async | Slideshow/video build |
| Video Enhancer | `video-enhancer` | Async | Enhance/upscale options |
| Video Speech Translator | `video-speech-translator` | Async | Video speech translation pipeline |
| Auto-Edit Video | `auto-edit-video` | Async | Automated editing pipeline |

### Audio and Speech Platform

<img src="audio.svg" alt="Audio and Speech Platform pipeline" width="100%">

Speech recognition, translation and voice output. The exact steps depend on the tool.

| Tool | You give | SNPro does | You get |
|---|---|---|---|
| Speech to Text | Audio or video | Transcribes (Whisper/ASR) | Text |
| Text to Speech | Text | Synthesizes a voice | Audio |
| Remove / Replace Audio | Video, optional new audio | Strips or swaps the track | Video |
| Speech Translator | Speech | Transcribes, translates, speaks | Translated audio |

<sub>Technical reference</sub>

| Tool | Slug | Mode | Notes |
|---|---|---|---|
| Speech to Text | `speech-to-text` | Async | Whisper/ASR flow |
| Text to Speech | `text-to-speech` | Sync/Async | TTS output |
| Remove / Replace Audio | `audio-remover` | Async | Audio strip/replace |
| Speech Translator | `speech-translator` | Async | Transcribe + translate + TTS |

### Image Platform

<img src="image.svg" alt="Image Platform pipeline" width="100%">

From an instant QR code to queued AI segmentation and compositing.

| Tool | You give | SNPro does | You get |
|---|---|---|---|
| QR Code Generator | Text or URL | Encodes instantly | PNG |
| AI Background Remover | Photo | Segments the subject | Cut-out image |
| AI Background Replacer | Photo and background | Composites with AI | New image |
| Photo Repair | Damaged or weak photo | Restores and enhances | Repaired image |

<sub>Technical reference</sub>

| Tool | Slug | Mode | Notes |
|---|---|---|---|
| QR Code Generator | `qr-code` | Sync | Instant PNG result |
| AI Background Remover | `background-remover` | Async | AI segmentation |
| AI Background Replacer | `background-replacer` | Async | AI compositing |
| Photo Repair | `photo-repair` | Async | Restoration/enhancement |

### Documents Platform

<img src="docs.svg" alt="Documents Platform pipeline" width="100%">

Convert and combine files without leaving the workspace.

| Tool | You give | SNPro does | You get |
|---|---|---|---|
| PDF to Word | PDF | Converts the document | Word file |
| Combine to PDF | Documents or images | Merges in order | One PDF |

<sub>Technical reference</sub>

| Tool | Slug | Mode | Notes |
|---|---|---|---|
| PDF to Word | `pdf-to-word` | Async | Document conversion |
| Combine to PDF | `combine-pdf` | Async/Sync | Merge documents/images |

## Design and UX

### Goals

- **Simple first run:** clear CTA and an `upload → process → download` flow.
- **Trust and clarity:** private-per-account messaging, visible job status, honest errors.
- **Modern product feel:** navy/amber identity, soft surfaces, strong hierarchy, responsive cards.
- **Low friction:** dashboard quick actions, searchable catalog, consistent tool layout.

### App layout

```text
┌─────────────────────────────────────────────────────────┐
│ App Shell (base.html)                                   │
│ ┌────────────┬────────────────────────────────────────┐ │
│ │ Sidebar    │ Page header / hero / welcome card      │ │
│ │ - Brand    ├────────────────────────────────────────┤ │
│ │ - Nav      │ Work area: cards, forms, stats, tables │ │
│ │ - Tools    ├────────────────────────────────────────┤ │
│ │ - Account  │ Result / status / history / CTA        │ │
│ └────────────┴────────────────────────────────────────┘ │
│ Footer: product, legal and status links                 │
└─────────────────────────────────────────────────────────┘
```

### Templates

```text
app/templates/
  base.html                  # App shell: nav, theme, flash messages, footer
  main/landing.html          # Hero, workflow, value props, catalog, CTA
  main/dashboard.html        # Welcome, stats, frequent tools, search/filter, jobs
  auth/*.html                # Split layout: value panel + form
  tools/_tool_layout.html    # Shared tool frame (title/icon/form/how-it-works/limits)
  tools/*.html               # Tool-specific forms
  tools/job_status.html      # Job progress/result state
  tools/history.html         # Job history table/actions
  admin/*.html               # Admin views
```

### Stylesheets

```text
app/static/css/
  tokens.css      # Design tokens (colors, spacing, radii, shadows, dark/light)
  style.css       # Base components/layout
  redesign.css    # Polish layer (hero/cards/forms/tool workspace/job UI)
  components.css  # Shared component styles
  pages/*.css     # Page-specific styles
```

## Motion System

**Principles:** motion communicates state, stays short, respects `prefers-reduced-motion`, and animates only `transform` and `opacity` where possible.

| Token (recommended) | Value | Use |
|---|---|---|
| `--motion-fast` | `120ms` | Hover/focus feedback |
| `--motion-base` | `220ms` | Card/button/state transitions |
| `--motion-slow` | `360ms` | Page section reveal |
| `--ease-standard` | `cubic-bezier(.2,.8,.2,1)` | General UI |
| `--ease-emphasis` | `cubic-bezier(.2,0,0,1)` | Entry emphasis |

| Element | Motion |
|---|---|
| Landing hero | Staggered fade/slide-in on load |
| Tool cards | Hover lift, shadow, icon accent |
| Buttons and inputs | Focus ring, color transition |
| Auth panels | Subtle panel reveal |
| Dashboard stats | Value reveal when visible |
| Job status | Progress bar and state color transitions |
| Job running | Spinner/pulse (reduced-motion safe) |
| Alerts and toasts | Fade in/out |
| Page sections | Optional scroll reveal |

## Workflow at a Glance

<img src="workflow.svg" alt="SNPro request workflow" width="100%">

| Step | What happens | What you see |
|---|---|---|
| 1. Submit | You upload a file or enter a link or text | The tool form |
| 2. Validate | Login, ownership, input and disk-space preflight | A clear error if rejected |
| 3. Route | Instant tools run now; heavy tools become jobs | Result or job status page |
| 4. Create job | A `pending` record is saved | A job in History |
| 5. Queue | The task goes to Redis | Waiting state |
| 6. Work | A `light`, `heavy` or `whisper` worker runs it | Progress updates |
| 7. Result | Output is stored for your account | Download, re-run or delete |

## System Architecture

```mermaid
flowchart LR
  U([User Browser]):::trigger --> W[Flask Web App]:::app

  subgraph WEB[Web layer]
    W --> T[Templates + Static]:::app
    W --> H[healthz / readyz]:::app
  end

  subgraph QUEUE[Queue layer]
    R[(Redis Broker)]:::queue
    C1[Worker: light]:::worker
    C2[Worker: heavy]:::worker
    C3[Worker: whisper]:::worker
    R --> C1 & C2 & C3
  end

  subgraph DATA[Data layer]
    DB[(SQLite / Postgres)]:::data
    S[(uploads / outputs)]:::data
  end

  W -- enqueue --> R
  W --> DB & S
  C1 & C2 & C3 --> DB
  C1 & C2 & C3 --> S

  classDef trigger fill:#d9f7e8,stroke:#1f9d63,color:#0b1228
  classDef app fill:#dce9ff,stroke:#2f6fed,color:#0b1228
  classDef queue fill:#fff0d1,stroke:#f5a524,color:#0b1228
  classDef worker fill:#eee2ff,stroke:#8b5cf6,color:#0b1228
  classDef data fill:#eceef4,stroke:#56648f,color:#0b1228
```

| Layer | Responsibility |
|---|---|
| **Web** (Flask/Gunicorn) | Auth, validation, uploads, DB writes, task dispatch, status/download endpoints |
| **Workers** (Celery) | Heavy, AI and media tasks; update job status, progress and result |
| **Redis** | Broker and result backend, isolated per environment/DB index |
| **Storage** | Per-user uploads, outputs and temp files; cleanup/retention tasks |
| **Alembic** | Authoritative schema management |

## Core Workflows

### User journey

```mermaid
flowchart LR
  A([Landing]):::t --> B[Register / Login] --> C[Dashboard] --> D[Select tool] --> E[Input + validate] --> F{Sync?}
  F -- Yes --> G[Result ready]:::ok
  F -- No --> H[Queued / running] --> I[Job status page] --> G
  G --> J[Download]:::ok
  G --> K[History / re-run / delete]
  classDef t fill:#d9f7e8,stroke:#1f9d63,color:#0b1228
  classDef ok fill:#fff0d1,stroke:#f5a524,color:#0b1228
```

### Async job processing

```mermaid
sequenceDiagram
  autonumber
  participant U as User
  participant W as Flask Web
  participant DB as Database
  participant R as Redis
  participant C as Celery Worker
  participant S as Storage

  U->>W: Submit form/file
  W->>W: Validate + preflight
  W->>DB: Create job (pending)
  W->>R: Enqueue task
  W-->>U: Redirect to job status
  C->>R: Consume task
  C->>DB: Mark running + progress
  C->>S: Write output
  C->>DB: Success / failure / cancelled
  U->>W: Poll / SSE status
  W->>DB: Read job state
  W-->>U: Progress / result
  U->>W: Download
  W->>S: Stream file
```

## CI/CD Pipeline

```mermaid
flowchart LR
  A([Branch]):::t --> B[Code + tests] --> C[Ruff] --> D[Pytest] --> E[Migration check] --> F[E2E smoke] --> G[Review] --> H{Gates pass?}
  H -- Yes --> I[Merge / deploy]:::ok
  H -- No --> B
  classDef t fill:#d9f7e8,stroke:#1f9d63,color:#0b1228
  classDef ok fill:#fff0d1,stroke:#f5a524,color:#0b1228
```

**Recommended quality gates**

1. Lint: `ruff check .`
2. Tests: `pytest -q` (migration-aware fixtures)
3. Migration: `flask --app run db upgrade` on a fresh DB
4. Security: dependency audit / SAST
5. Build smoke: app import/startup check
6. Isolated E2E smoke: login, one sync tool, one async tool, job status, download
7. Artifacts: test report, coverage, RC manifest/hash

**Safe release:** build the artifact, run migrations in a controlled step, deploy web and workers, check `/healthz` and `/readyz`, then monitor queue depth, failures and job duration.

```text
ci.yml
  - lint        (ruff)
  - test        (pytest, isolated redis/db)
  - migration   (fresh db upgrade)
  - smoke-e2e   (Playwright or API smoke)
  - package     (docker build)
```

## Project Structure

```text
app/
  __init__.py       # App factory, security headers, blueprints, migration-first guard
  auth/             # Auth routes/forms/email verification/reset
  main/             # Landing/dashboard/pages
  tools/            # Tool routes, tasks, registry/services
  admin/            # Admin views
  templates/        # Jinja UI
  static/           # CSS/JS/assets
config.py           # Env-driven config
extensions.py       # db/login/csrf/limiter/celery/migrate
models.py           # User, Job
migrations/         # Alembic env + versions
run.py              # Local Flask entry
celery_worker.py    # Worker entry
Dockerfile / docker-compose.yml / Caddyfile
```

## Quick Start (Windows)

**Prerequisites:** Python 3.10+, Redis (local or Docker), FFmpeg on PATH, plus optional AI dependencies for the tools you use.

**1. Configure.** Copy `.env.example` to `.env` and set at least `FLASK_SECRET_KEY`, `DATABASE_URL` (or default SQLite), `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND`, and `MAIL_*` for real email.

**2. Install, migrate and run.**

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt

.\venv\Scripts\python.exe -m flask --app run db upgrade   # required
.\venv\Scripts\python.exe run.py
```

**3. Start workers** in a second terminal.

```powershell
.\venv\Scripts\python.exe -m celery -A celery_worker.celery worker --loglevel=info -P solo -Q light,heavy,whisper
```

> [!CAUTION]
> Use isolated Redis DBs for dev and test. Never point test workers at shared or production Redis DBs.

## Supabase (optional)

Supabase provides **managed PostgreSQL only**. SNPro keeps its own Flask-Login auth and local `storage/`, so Supabase Auth and Storage are not used.

Linked project: `SNPro_Tech` (`bcojbfkgngcdcskrcdak`, region `ap-northeast-1`, PostgreSQL 17).

<details>
<summary><b>Show setup steps</b></summary>

### 1. CLI setup

```powershell
npx supabase init                                   # creates supabase/config.jsonc
npx supabase login                                  # once per machine
npx supabase link --project-ref bcojbfkgngcdcskrcdak
```

### 2. Connection string

Dashboard → **Project Settings → Database → Connection string → Session pooler** (port `5432`).

Use the session pooler for Flask **and** Celery: workers are long-lived, and transaction pooling (port `6543`) does not support all session-level features.

```dotenv
# .env  (never commit this)
DATABASE_URL=postgresql://postgres.<project-ref>:<db-password>@aws-1-ap-northeast-1.pooler.supabase.com:5432/postgres
```

URL-encode special characters in the password (`@` becomes `%40`).

### 3. Apply the schema

```powershell
.\venv\Scripts\python.exe -m flask --app run db upgrade
```

If tables were created earlier with `db.create_all()` (no `alembic_version`), stamp the baseline instead:

```powershell
.\venv\Scripts\python.exe -m flask --app run db stamp 001_baseline
```

### 4. Verify

```powershell
.\venv\Scripts\python.exe -c "from app import create_app; app=create_app(); c=app.test_client(); r=c.get('/healthz'); print(r.status_code, r.get_data(as_text=True))"
```

Healthy means HTTP 200 with `"db":"ok"`, plus ffmpeg/redis/queue status.

### 5. Local stack (needs Docker)

`npx supabase start` boots Postgres on `127.0.0.1:54322` (API on `:54321`):

```dotenv
DATABASE_URL=postgresql://postgres:postgres@127.0.0.1:54322/postgres
```

Stop it with `npx supabase stop`.

### Notes

- `psycopg2-binary` is the driver, pinned in `requirements.txt`.
- For non-SQLite URLs, `config.py` enables `pool_pre_ping` and `pool_recycle` so dropped connections recover.
- Give workers the same `DATABASE_URL`, and set `FORCE_HTTPS=1` once served over HTTPS.
- `supabase/.temp/` is gitignored; commit `supabase/config.jsonc`.

</details>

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

## Quality and Verification

```powershell
# Lint
.\venv\Scripts\python.exe -m ruff check .

# Focused tests
.\venv\Scripts\python.exe -m pytest tests/test_smoke.py tests/test_health_readiness.py -q

# Full tests (env-dependent tests may skip without isolated services)
.\venv\Scripts\python.exe -m pytest -q
```

## Security, Performance and Reliability

| Area | Measures |
|---|---|
| **Security** | CSRF protection, password hashing, login/ownership checks, per-user storage isolation, security headers, ProxyFix, rate limiting |
| **Performance** | Queue separation (`light/heavy/whisper`), async processing, disk-space preflight, storage cleanup |
| **Reliability** | Migration-first startup, broker isolation guard, job status tracking, idempotent cancel/delete, health/readiness endpoints |

## Known RC Constraints

- The original project DB incident is unresolved (`instance/snpro.db` damaged; original Flask still running). **Do not auto-recover.**
- Some tests still need a migration-aware fixture refactor in the RC full suite.
- Full 16-tool E2E and heavy/whisper production-like validation are not signed off.
- Gmail delivery requires valid SMTP/App Password credentials.

## Roadmap to Production

- [ ] Finish RC test stabilization (all non-env-gated tests green)
- [ ] Run full user-journey E2E (register, verify, login, upload, process, download, history, delete, errors)
- [ ] Validate all 16 tools with real inputs, outputs and dependency matrix
- [ ] Validate `light/heavy/whisper` workers under isolated Redis
- [ ] Add CI gates and a release checklist
- [ ] Authorized original-environment recovery and controlled integration

---

<div align="center">

**SNPro** · Upload, process, download

Maintained for SNPro RC engineering and validation workflow.

[Back to top](#snpro)

</div>
