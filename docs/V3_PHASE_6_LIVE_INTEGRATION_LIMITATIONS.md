# V3 Phase 6 — Live Integration Limitations

Live integration tests NOT performed/authorized:
- SMTP (real delivery)
- Google OAuth live provider
- Redis/Celery production/shared workers
- Paid/External AI APIs (Gemini/ElevenLabs/gTTS/yt-dlp remote etc.)

Missing prerequisites: explicit authorization, safe sandbox credentials/environment, isolated worker/broker, and no-cost approval.

No secrets were searched for/exposed.