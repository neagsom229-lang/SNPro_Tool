# V3 Local TTS / Translation Design

## Text to Speech (implemented)
- Provider order (auto): local Windows SAPI (offline) when language has installed voice; else gTTS (network) fallback; ElevenLabs only when explicitly requested.
- Local SAPI: uses .NET `System.Speech.Synthesis` via PowerShell (no new Python dependency). Enumerates installed voices, selects by language/culture. Synthesizes WAV then converts to MP3 via ffmpeg.
- Installed voices detected: Microsoft David Desktop (en-US, Male), Microsoft Zira Desktop (en-US, Female).
- Supported offline SAPI language mapping: `en -> en-US` (only installed voices).
- Provider is recorded in job `result_meta.engine_used/provider` and surfaced in job message.
- ElevenLabs auto-call disabled to avoid quota/key misuse; explicit provider selection required.

## Translation (implemented code, model blocked)
- New local engine: Argos model packages loaded directly via `ctranslate2` + `sentencepiece` (no heavy argostranslate/stanza/spacy dependency chain).
- Model cache: `ARGOS_PACKAGES_DIR` env or default `%LOCALAPPDATA%\SNPro\model-cache\argos`.
- Package format: official `.argosmodel` zip containing ctranslate2 model + sentencepiece.model.
- `translate_text()` prefers local Argos model when source/target pair is installed; falls back to existing Google/DeepL/NLLB only when configured/available.
- Clear error when pair/model missing (lists installed pairs).
- Official package index: https://raw.githubusercontent.com/argosopentech/argospm-index/main/index.json
- Identified official packages: `translate-en_es` (v1.0), `translate-es_en` (v1.9) from argos.net links in index.
- Blocker: en_es server object is ~87MB; download was slow and interrupted in session; es_en not cached. No model committed to repo.

## Dependencies added (venv only)
- `ctranslate2==4.9.5` (MIT-style/open source; CTranslate2 project) - already-compatible with installed torch CPU env.
- `sentencepiece==0.2.3`
- `PyYAML` (ctranslate2 dep)
No global installs.
