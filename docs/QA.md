# SNPro System - Quality Assurance & Operations Guide

## Tool Operational Matrix

| Tool | Sample Input | Expected Output | Queue | Limits | Known Caveats |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Video Downloader** | YouTube/TikTok URL | MP4 video or MP3 audio | light | Max 500MB (enforced in config.py:64) | Some sites require cookies export |
| **Speech to Text** | MP3 / WAV audio file | Plain text transcript | light | Max 500MB (enforced in config.py:64) | Google Speech Recognition requires internet connection |
| **Video to Frames** | MP4 video file | ZIP of sequential JPEGs | light | Max 500MB (enforced in config.py:64) | High frame rates produce large ZIPs |
| **PDF to Word** | PDF document (.pdf) | Editable Word doc (.docx) | light | Max 500MB (enforced in config.py:64) | Scanned PDFs need OCR |
| **Images to Video** | Multiple image files | MP4 slideshow video | heavy | Min 2 images | Ken Burns & AI voiceover add processing time |
| **QR Code Generator** | Text / URL string | PNG QR code image | light (sync) | Instant | None |
| **Text to Speech** | Text string | MP3 audio file | light (sync) | Instant | Google TTS rate limits apply |
| **AI Background Remover** | Photo image | Transparent PNG | light | Max 500MB (enforced in config.py:64) | First run downloads ~5MB u2netp model |
| **AI Background Replacer** | Subject photo + BG photo | Composite PNG image | light | Max 500MB (enforced in config.py:64) | Complex lighting needs contrast |
| **Photo Repair** | Old/noisy photo | Restored/denoised image | light | Max 500MB (enforced in config.py:64) | Preserves original colors |
| **Remove/Replace Audio** | Video file (+ optional audio) | Modified MP4 video | light | Max 500MB (enforced in config.py:64) | Audio sample rate matching required |
| **Video Enhancer** | Video file | Enhanced MP4 (up to 4K) | heavy | Max 15 min (enforced in app/tools/tasks.py:930), Max 500MB (config.py:64) | AI upscaling is CPU/GPU intensive |
| **Speech Translator** | Audio file + target language | Translated audio MP3 | light | Max 500MB (enforced in config.py:64) | Relies on transcription + translation + TTS pipeline |
| **Combine to PDF** | Multiple files (images/PDFs/text) | Merged PDF document | light | Max 500MB (enforced in config.py:64) | Multi-format layout rendering |
| **Video Speech Translator** | Video file + target language | Dubbed video MP4 + SRT | heavy | Max 500MB (enforced in config.py:64) | Dubbing generation takes time |
| **Auto-Edit Video** | Multiple video clips | Polished MP4 video | heavy | Min clip 2s (enforced in app/tools/tasks.py:1405), Max 500MB (config.py:64) | Highlight detection & silence trimming |

## Startup Commands

### 1. Start Redis Server
```powershell
redis-server
```

### 2. Start Celery Worker (Windows - prefork is unreliable on Windows; use solo or thread pool)
```powershell
celery -A celery_worker.celery worker -P solo -Q heavy,light,whisper --loglevel=info
```

### 3. Start Celery Worker (Linux / macOS)
```bash
celery -A celery_worker.celery worker -Q heavy,light,whisper --concurrency=2 --loglevel=info
```

### 4. Start Celery Beat (Scheduled cleanup & watchdog)
```powershell
celery -A celery_worker.celery beat --loglevel=info
```

### 5. Start Flask Web Server
```powershell
python run.py
```
