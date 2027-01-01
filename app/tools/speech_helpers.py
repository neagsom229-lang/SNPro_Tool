"""
app/tools/speech_helpers.py

Helper functions for the Speech-to-Speech Translator tool.

Pipeline:
    audio -> transcribe_audio (Whisper) -> text
    text -> translate_text() -> translated text
    translated text -> synthesize_speech() -> mp3
"""

from __future__ import annotations

import os
import logging
import shutil
import subprocess
from dataclasses import dataclass
from typing import Optional

logger = logging.getLogger(__name__)

# --------------------------------------------------------------------------
# Configuration
# --------------------------------------------------------------------------

GOOGLE_TRANSLATE_API_KEY = os.environ.get("GOOGLE_TRANSLATE_API_KEY")
DEEPL_API_KEY = os.environ.get("DEEPL_API_KEY")
ELEVENLABS_API_KEY = os.environ.get("ELEVENLABS_API_KEY")
ELEVENLABS_DEFAULT_VOICE_ID = os.environ.get("ELEVENLABS_DEFAULT_VOICE_ID", "21m00Tcm4TlvDq8ikWAM")

# Full language menu exposed in the UI. code -> display name.
SUPPORTED_LANGUAGES = {
    "en": "English",
    "es": "Spanish",
    "fr": "French",
    "de": "German",
    "km": "Khmer",
    "zh": "Chinese (Mandarin)",
    "ja": "Japanese",
    "ar": "Arabic",
    "ru": "Russian",
    "hi": "Hindi",
    "pt": "Portuguese",
    "it": "Italian",
    "ko": "Korean",
    "vi": "Vietnamese",
    "th": "Thai",
    "id": "Indonesian",
}

ALLOWED_AUDIO_EXTENSIONS = {"mp3", "wav", "m4a", "ogg", "flac"}
MAX_UPLOAD_MB = 50
MAX_TRANSLATE_CHARS = 5000  # guard against accidentally billing/blocking on runaway input

@dataclass
class TranslationResult:
    source_text: str
    translated_text: str
    detected_source_lang: Optional[str]
    engine_used: str

# --------------------------------------------------------------------------
# Translation cache
# --------------------------------------------------------------------------
# Repeated translation requests are common in practice (a user re-running a
# job after tweaking an unrelated option, or a batch containing duplicate
# clips) and every engine here is a paid/rate-limited API call. A small
# bounded cache avoids paying for - and waiting on - the same request twice
# within a worker process's lifetime, with no persistence/eviction policy
# needed beyond a simple size cap (this is a latency/cost optimization, not
# a correctness-critical cache, so "good enough" beats "perfectly precise").
_TRANSLATION_CACHE = {}
_TRANSLATION_CACHE_MAX_SIZE = 256


def _translation_cache_key(text, target_lang, source_lang):
    return (text, target_lang, source_lang or "auto")


def _translation_cache_get(text, target_lang, source_lang):
    return _TRANSLATION_CACHE.get(_translation_cache_key(text, target_lang, source_lang))


def _translation_cache_set(text, target_lang, source_lang, result):
    if len(_TRANSLATION_CACHE) >= _TRANSLATION_CACHE_MAX_SIZE:
        # Evict an arbitrary (oldest-inserted, in practice, on CPython)
        # entry rather than tracking real LRU order - simplicity over
        # precision for a cache whose only job is cutting duplicate calls.
        _TRANSLATION_CACHE.pop(next(iter(_TRANSLATION_CACHE)))
    _TRANSLATION_CACHE[_translation_cache_key(text, target_lang, source_lang)] = result

# --------------------------------------------------------------------------
# 1. Transcription – Whisper (Consolidated with shared ai_helpers cache)
# --------------------------------------------------------------------------

def transcribe_audio(audio_path: str, lang_code: Optional[str] = None) -> dict:
    """
    Transcribe an audio file using Whisper (open-source, 99 languages).
    Consolidated to use ai_helpers.transcribe_with_whisper and the shared model cache.
    Returns dict with keys: text, detected_lang, duration_seconds.
    """
    import subprocess

    duration_seconds = 0.0
    try:
        cmd = [
            "ffprobe",
            "-v", "error",
            "-show_entries", "format=duration",
            "-of", "csv=p=0",
            audio_path
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=30, check=True)
        duration_seconds = float(res.stdout.strip())
    except Exception:
        logger.warning("ffprobe failed to get duration for %s, falling back to librosa", audio_path, exc_info=True)
        try:
            import librosa
            audio, sr = librosa.load(audio_path, sr=16000, mono=True)
            duration_seconds = len(audio) / sr
        except Exception:
            logger.exception("librosa fallback also failed for %s", audio_path)
            duration_seconds = 0.0

    from app.tools.ai_helpers import transcribe_with_whisper
    res = transcribe_with_whisper(audio_path, language=lang_code, duration_hint=duration_seconds)
    text = res.get("text", "").strip()
    detected_lang = res.get("detected_lang", lang_code or "unknown")

    logger.info("Transcribed %.1fs of audio -> %d chars (lang=%s)", duration_seconds, len(text), detected_lang)

    return {
        "text": text,
        "detected_lang": detected_lang,
        "duration_seconds": duration_seconds,
    }

# --------------------------------------------------------------------------
# 2. Translation (Google → DeepL → NLLB-200)
# --------------------------------------------------------------------------

def _translate_with_google(text: str, target_lang: str, source_lang: Optional[str]) -> str:
    """
    Free translation via deep-translator.
    Google first (4000-char chunks); falls to MyMemory on rate-limit,
    re-chunked to 450 chars to respect MyMemory's 500-char limit.
    """
    import time
    from deep_translator import GoogleTranslator, MyMemoryTranslator
    from deep_translator.exceptions import TooManyRequests

    tgt = (target_lang or "en").lower()
    src = (source_lang or "auto").lower()

    mymemory_map = {
        "en": "en-GB", "km": "km-KH", "zh": "zh-CN", "ja": "ja-JP",
        "ko": "ko-KR", "fr": "fr-FR", "es": "es-ES", "de": "de-DE",
        "th": "th-TH", "vi": "vi-VN", "ru": "ru-RU", "hi": "hi-IN",
        "ar": "ar-SA", "pt": "pt-PT", "it": "it-IT", "id": "id-ID",
    }
    mm_src = mymemory_map.get(src, "en-GB")
    mm_tgt = mymemory_map.get(tgt, "en-GB")

    # Track whether Google is dead for this task — one failure = skip for all
    # remaining chunks, saves ~30s per chunk when we're IP-blocked.
    google_dead = [False]

    def translate_google(chunk: str):
        """Return translated chunk via Google, or None on failure."""
        if google_dead[0]:
            return None
        for attempt in range(2):  # 2 tries, then mark dead
            try:
                return GoogleTranslator(source=src, target=tgt).translate(chunk)
            except TooManyRequests:
                if attempt == 0:
                    logger.warning("Google rate limit — one short retry")
                    time.sleep(5)
                else:
                    logger.warning("Google dead for this task — using MyMemory only")
                    google_dead[0] = True
            except Exception:
                logger.exception("Google chunk failed — using MyMemory only")
                google_dead[0] = True
                return None
        return None

    def translate_mymemory(chunk: str) -> str:
        """Translate via MyMemory. Chunk must be ≤ 500 chars."""
        # MyMemory caps at 500 chars — split further if needed.
        parts = [chunk[i:i + 450] for i in range(0, len(chunk), 450)]
        out = []
        for part in parts:
            try:
                out.append(MyMemoryTranslator(source=mm_src, target=mm_tgt).translate(part))
                time.sleep(0.3)
            except Exception:
                logger.exception("MyMemory chunk failed — keeping original text")
                out.append(part)
        return " ".join(out)

    # Google chunks are 4000 chars; MyMemory sub-chunks internally.
    chunks = [text[i:i + 4000] for i in range(0, len(text), 4000)]

    out_parts = []
    for i, chunk in enumerate(chunks):
        result = translate_google(chunk)
        if result is None:
            result = translate_mymemory(chunk)
        out_parts.append(result)
        logger.info("Translated chunk %d/%d", i + 1, len(chunks))
        if i < len(chunks) - 1:
            time.sleep(0.5)

    return " ".join(out_parts)

def _translate_with_deepl(text: str, target_lang: str, source_lang: Optional[str]) -> str:
    import deepl  # type: ignore

    # DeepL doesn't support Khmer. Raise early so translate_text() skips it.
    if (target_lang or "").lower() in ("km", "khmer"):
        raise ValueError("DeepL does not support Khmer")

    translator = deepl.Translator(DEEPL_API_KEY)
    result = translator.translate_text(
        text,
        target_lang=target_lang.upper(),
        source_lang=source_lang.upper() if source_lang else None,
    )
    return result.text

_nllb_model = None
_nllb_tokenizer = None
_NLLB_LANG_MAP = {
    "en": "eng_Latn", "es": "spa_Latn", "fr": "fra_Latn", "de": "deu_Latn",
    "km": "khm_Khmr", "zh": "zho_Hans", "ja": "jpn_Jpan", "ar": "arb_Arab",
    "ru": "rus_Cyrl", "hi": "hin_Deva", "pt": "por_Latn", "it": "ita_Latn",
    "ko": "kor_Hang", "vi": "vie_Latn", "th": "tha_Thai", "id": "ind_Latn",
}

def _translate_with_nllb(text: str, target_lang: str, source_lang: Optional[str]) -> str:
    global _nllb_model, _nllb_tokenizer
    from transformers import AutoModelForSeq2SeqLM, AutoTokenizer # type: ignore

    if _nllb_model is None:
        model_name = "facebook/nllb-200-distilled-600M"
        logger.info("Loading NLLB-200 fallback translation model (%s)", model_name)
        _nllb_tokenizer = AutoTokenizer.from_pretrained(model_name)
        _nllb_model = AutoModelForSeq2SeqLM.from_pretrained(model_name)

    src_code = _NLLB_LANG_MAP.get(source_lang or "en", "eng_Latn")
    tgt_code = _NLLB_LANG_MAP.get(target_lang, "eng_Latn")

    _nllb_tokenizer.src_lang = src_code
    encoded = _nllb_tokenizer(text, return_tensors="pt", truncation=True, max_length=512)
    forced_bos_token_id = _nllb_tokenizer.convert_tokens_to_ids(tgt_code)

    generated = _nllb_model.generate(**encoded, forced_bos_token_id=forced_bos_token_id, max_new_tokens=512)
    return _nllb_tokenizer.batch_decode(generated, skip_special_tokens=True)[0]

# --------------------------------------------------------------------------
# Local Argos model translation (offline, uses ctranslate2 + sentencepiece)
# --------------------------------------------------------------------------
_ARGOS_TRANSLATORS = {}

def _argos_model_dir():
    # Outside repo by default; override with ARGOS_PACKAGES_DIR.
    env = os.environ.get("ARGOS_PACKAGES_DIR")
    if env:
        return env
    return os.path.join(os.path.expanduser("~"), "AppData", "Local", "SNPro", "model-cache", "argos")


def _find_argos_model_path(from_code: str, to_code: str):
    base = _argos_model_dir()
    if not os.path.isdir(base):
        return None
    # Prefer exact match in filename like translate-en_es-*
    candidates = []
    for name in os.listdir(base):
        lower = name.lower()
        if lower.endswith('.argosmodel') and f"translate-{from_code}_{to_code}" in lower:
            candidates.append(os.path.join(base, name))
    if not candidates:
        return None
    # newest version-ish by name sort
    candidates.sort(reverse=True)
    return candidates[0]


def _load_argos_translator(from_code: str, to_code: str):
    key = (from_code, to_code)
    if key in _ARGOS_TRANSLATORS:
        return _ARGOS_TRANSLATORS[key]
    model_path = _find_argos_model_path(from_code, to_code)
    if not model_path:
        return None
    try:
        import ctranslate2
        import sentencepiece as spm
        import zipfile
        import tempfile
        import shutil
    except Exception as e:
        logger.warning("Argos local translation unavailable (missing deps): %s", e)
        return None
    tmp = tempfile.mkdtemp(prefix="snpro_argos_")
    try:
        with zipfile.ZipFile(model_path, 'r') as z:
            z.extractall(tmp)
        # find model dir (contains model/ and sentencepiece.model)
        # common layouts: <root>/model + <root>/sentencepiece.model OR nested
        # locate sentencepiece.model
        sp_path = None
        model_dir = None
        for dirpath, dirs, files in os.walk(tmp):
            if 'sentencepiece.model' in files:
                sp_path = os.path.join(dirpath, 'sentencepiece.model')
            if 'model' in dirs:
                candidate = os.path.join(dirpath, 'model')
                # ctranslate2 model dir contains model.bin
                if os.path.exists(os.path.join(candidate, 'model.bin')) or os.path.exists(os.path.join(candidate, 'shared_vocabulary.txt')) or os.path.isdir(candidate):
                    model_dir = candidate
        if not sp_path or not model_dir:
            logger.warning("Argos model package missing expected files: %s", model_path)
            return None
        sp = spm.SentencePieceProcessor(model_file=sp_path)
        translator = ctranslate2.Translator(model_dir, device="cpu")
        _ARGOS_TRANSLATORS[key] = (translator, sp, model_path)
        logger.info("Loaded local Argos model %s->%s from %s", from_code, to_code, model_path)
        return _ARGOS_TRANSLATORS[key]
    except Exception:
        shutil.rmtree(tmp, ignore_errors=True)
        logger.exception("Failed to load Argos model %s->%s", from_code, to_code)
        return None


def _argos_package_license_note(model_path: str):
    # Best-effort: read metadata.json from package
    try:
        import json
        import zipfile
        with zipfile.ZipFile(model_path, 'r') as z:
            # metadata may be at root or nested
            names = z.namelist()
            meta_name = next((n for n in names if n.endswith('metadata.json')), None)
            if meta_name:
                meta = json.loads(z.read(meta_name).decode('utf-8', errors='ignore'))
                return meta
    except Exception:
        return None
    return None


def _translate_with_argos_local(text: str, target_lang: str, source_lang: Optional[str]) -> str:
    src = (source_lang or "en").lower()
    tgt = (target_lang or "en").lower()
    if src == "auto":
        src = "en"
    loaded = _load_argos_translator(src, tgt)
    if not loaded:
        raise RuntimeError(
            f"No local Argos translation model installed for {src}->{tgt}. "
            f"Expected package like translate-{src}_{tgt}-*.argosmodel in {_argos_model_dir()}"
        )
    translator, sp, _model_path = loaded
    # Simple sentence-ish chunking to avoid very long inputs.
    import re
    chunks = [c.strip() for c in re.split(r'(?<=[.!????])\s+|\n+', text) if c.strip()]
    if not chunks:
        chunks = [text]
    # Further split long chunks
    final_chunks = []
    for c in chunks:
        if len(c) <= 500:
            final_chunks.append(c)
        else:
            # split by words
            words = c.split()
            cur = []
            cur_len = 0
            for w in words:
                cur.append(w)
                cur_len += len(w) + 1
                if cur_len >= 400:
                    final_chunks.append(' '.join(cur))
                    cur = []
                    cur_len = 0
            if cur:
                final_chunks.append(' '.join(cur))
    out_parts = []
    for chunk in final_chunks:
        tokens = sp.encode(chunk, out_type=str)
        # ctranslate2 expects list of tokens
        result = translator.translate_batch([tokens])
        # result[0].hypotheses[0] is list of tokens
        hyp = result[0].hypotheses[0]
        out_parts.append(sp.decode(hyp))
    return " ".join(out_parts).strip()


def available_argos_pairs():
    base = _argos_model_dir()
    pairs = []
    if not os.path.isdir(base):
        return pairs
    import re
    for name in os.listdir(base):
        m = re.search(r'translate-([a-z]{2,3})_([a-z]{2,3})', name.lower())
        if m:
            pairs.append((m.group(1), m.group(2)))
    return sorted(set(pairs))


def translate_text(text: str, target_lang: str, source_lang: Optional[str] = None) -> TranslationResult:
    if not text.strip():
        return TranslationResult(text, "", source_lang, "none")

    if len(text) > MAX_TRANSLATE_CHARS:
        raise ValueError(
            f"Text is {len(text)} characters, which exceeds the {MAX_TRANSLATE_CHARS}-character "
            f"limit for a single translation request. Split it into smaller chunks."
        )

    cached = _translation_cache_get(text, target_lang, source_lang)
    if cached is not None:
        logger.info("Translation cache hit (%d chars -> %s)", len(text), target_lang)
        return cached

    # Prefer genuine local offline Argos model when installed for the pair.
    src = (source_lang or "").lower()
    tgt = (target_lang or "").lower()
    if src and src != "auto":
        local = _load_argos_translator(src, tgt)
        if local is not None:
            try:
                translated = _translate_with_argos_local(text, tgt, src)
                result = TranslationResult(text, translated, src, "argos-local")
                _translation_cache_set(text, target_lang, source_lang, result)
                return result
            except Exception:
                logger.exception("Local Argos translation failed, trying next engine")

    if GOOGLE_TRANSLATE_API_KEY:
        try:
            translated = _translate_with_google(text, target_lang, source_lang)
            result = TranslationResult(text, translated, source_lang, "google")
            _translation_cache_set(text, target_lang, source_lang, result)
            return result
        except Exception:
            logger.exception("Google Translate failed, trying next engine")

    if DEEPL_API_KEY:
        try:
            translated = _translate_with_deepl(text, target_lang, source_lang)
            result = TranslationResult(text, translated, source_lang, "deepl")
            _translation_cache_set(text, target_lang, source_lang, result)
            return result
        except Exception:
            logger.exception("DeepL failed, falling back to NLLB-200")

    # If no API keys configured, try local argos one more time with auto->en fallback hint
    # (do not guess wrong language; only attempt when source explicit)
    if not GOOGLE_TRANSLATE_API_KEY and not DEEPL_API_KEY:
        # try NLLB only if transformers/model available; else give clear error
        try:
            translated = _translate_with_nllb(text, target_lang, source_lang)
            result = TranslationResult(text, translated, source_lang, "nllb-200")
            _translation_cache_set(text, target_lang, source_lang, result)
            return result
        except Exception as e:
            pairs = available_argos_pairs()
            raise RuntimeError(
                f"No translation engine available for {src or 'auto'}->{tgt}. "
                f"Local Argos pairs installed: {pairs}. "
                f"Configure GOOGLE_TRANSLATE_API_KEY/DEEPL_API_KEY or install an Argos model package. "
                f"Original error: {e}"
            ) from e

    translated = _translate_with_nllb(text, target_lang, source_lang)
    result = TranslationResult(text, translated, source_lang, "nllb-200")
    _translation_cache_set(text, target_lang, source_lang, result)
    return result

# --------------------------------------------------------------------------
# 3. Speech synthesis (ElevenLabs + local Windows SAPI + gTTS)
# --------------------------------------------------------------------------

# SAPI culture mapping for installed Windows voices (verified by environment probe).
# Only languages with an installed local voice are genuinely supported offline.
_SAPI_LANG_TO_CULTURE = {
    "en": "en-US",
}

def list_windows_sapi_voices():
    """Return installed Windows SAPI voices via .NET System.Speech (offline, no deps)."""
    import json
    if os.name != "nt":
        return []
    ps = r"""
Add-Type -AssemblyName System.Speech
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
$s.GetInstalledVoices() | ForEach-Object {
  $v = $_.VoiceInfo
  [PSCustomObject]@{Name=$v.Name; Culture=$v.Culture.Name; Gender=$v.Gender.ToString(); Age=$v.Age.ToString(); Enabled=$_.Enabled}
} | ConvertTo-Json -Depth 4
"""
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps],
                           capture_output=True, text=True, timeout=30)
        if r.returncode != 0:
            return []
        raw = (r.stdout or "").strip()
        if not raw:
            return []
        data = json.loads(raw)
        if isinstance(data, dict):
            data = [data]
        return [v for v in data if v.get("Enabled", True)]
    except Exception:
        logger.exception("Failed to enumerate Windows SAPI voices")
        return []


def _select_sapi_voice(lang_code: str, voices=None):
    culture = _SAPI_LANG_TO_CULTURE.get((lang_code or "").lower())
    if not culture:
        return None
    if os.name != "nt":
        if _find_espeak_executable():
            return {"Name": "espeak-ng", "Culture": culture}
        return None
    voices = voices if voices is not None else list_windows_sapi_voices()
    matches = [v for v in voices if str(v.get("Culture", "")).lower() == culture.lower()]
    if not matches:
        return None
    matches.sort(key=lambda v: str(v.get("Name", "")))
    return matches[0]


def synthesize_with_windows_sapi(text: str, lang_code: str, output_path: str) -> str:
    """Genuine offline TTS using Windows System.Speech (SAPI5). Outputs MP3."""
    import json
    import tempfile

    voices = list_windows_sapi_voices()
    voice = _select_sapi_voice(lang_code, voices)
    if not voice:
        supported = sorted(_SAPI_LANG_TO_CULTURE.keys())
        raise ValueError(
            f"No installed Windows SAPI voice supports language '{lang_code}'. "
            f"Offline SAPI supported language codes: {supported}. "
            f"Installed voices: {[v.get('Name') for v in voices]}"
        )

    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as tf:
        tf.write(text)
        text_path = tf.name
    wav_path = os.path.splitext(output_path)[0] + ".wav"
    voice_name = voice["Name"]
    ps_script = f"""
Add-Type -AssemblyName System.Speech
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
$s.SelectVoice({json.dumps(voice_name)})
$text = [System.IO.File]::ReadAllText({json.dumps(text_path)}, [System.Text.Encoding]::UTF8)
$s.SetOutputToWaveFile({json.dumps(wav_path)})
try {{ $s.Speak($text) }} finally {{ $s.Dispose() }}
"""
    script_path = wav_path + ".ps1"
    try:
        with open(script_path, "w", encoding="utf-8") as sf:
            sf.write(ps_script)
        r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", script_path],
                           capture_output=True, text=True, timeout=120)
        if r.returncode != 0:
            raise RuntimeError(f"Windows SAPI TTS failed: {(r.stderr or r.stdout or '').strip()[:500]}")
        if not os.path.exists(wav_path) or os.path.getsize(wav_path) == 0:
            raise RuntimeError("Windows SAPI TTS produced no audio file.")
        if output_path.lower().endswith(".mp3"):
            cmd = ["ffmpeg", "-y", "-i", wav_path, "-acodec", "libmp3lame", "-q:a", "4", output_path]
            conv = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
            if conv.returncode != 0 or not os.path.exists(output_path):
                raise RuntimeError(f"WAV-to-MP3 conversion failed: {(conv.stderr or '').strip()[-500:]}")
            try:
                os.remove(wav_path)
            except OSError:
                pass
        else:
            if output_path != wav_path:
                os.replace(wav_path, output_path)
        return output_path
    finally:
        for pth in (text_path, script_path):
            try:
                if os.path.exists(pth):
                    os.remove(pth)
            except OSError:
                pass


def _find_espeak_executable():
    return shutil.which("espeak-ng") or shutil.which("espeak")


def synthesize_with_espeak(text: str, lang_code: str, output_path: str) -> str:
    """Genuine offline TTS using espeak-ng/espeak on non-Windows platforms."""
    executable = _find_espeak_executable()
    if not executable:
        raise RuntimeError("eSpeak TTS is not installed.")
    if not shutil.which("ffmpeg"):
        raise RuntimeError("FFmpeg is required to encode eSpeak output as MP3.")

    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    wav_path = os.path.splitext(output_path)[0] + ".wav"
    language = (lang_code or "en").lower()
    voice_map = {
        "en": "en-us",
        "es": "es",
        "fr": "fr-fr",
        "de": "de",
        "zh": "zh",
        "ja": "ja",
        "ar": "ar",
        "ru": "ru",
        "hi": "hi",
        "pt": "pt",
        "it": "it",
        "ko": "ko",
        "vi": "vi",
        "th": "th",
        "id": "id",
    }
    try:
        spoken = subprocess.run(
            [executable, "-v", voice_map.get(language, language), "-w", wav_path, text],
            capture_output=True,
            text=True,
            timeout=120,
        )
        if spoken.returncode != 0:
            raise RuntimeError(
                f"eSpeak TTS failed: {(spoken.stderr or spoken.stdout or '').strip()[:500]}"
            )
        if not os.path.exists(wav_path) or os.path.getsize(wav_path) == 0:
            raise RuntimeError("eSpeak TTS produced no audio file.")

        if output_path.lower().endswith(".mp3"):
            converted = subprocess.run(
                ["ffmpeg", "-y", "-i", wav_path, "-acodec", "libmp3lame", "-q:a", "4", output_path],
                capture_output=True,
                text=True,
                timeout=120,
            )
            if converted.returncode != 0 or not os.path.exists(output_path):
                raise RuntimeError(
                    f"WAV-to-MP3 conversion failed: {(converted.stderr or '').strip()[-500:]}"
                )
            os.remove(wav_path)
        else:
            if output_path != wav_path:
                os.replace(wav_path, output_path)
        return output_path
    finally:
        if os.path.exists(wav_path):
            try:
                os.remove(wav_path)
            except OSError:
                pass


def synthesize_with_elevenlabs(text: str, output_path: str, voice_id: Optional[str] = None) -> str:
    import requests
    voice_id = voice_id or ELEVENLABS_DEFAULT_VOICE_ID
    url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
    headers = {
        "xi-api-key": ELEVENLABS_API_KEY,
        "Content-Type": "application/json",
        "Accept": "audio/mpeg",
    }
    payload = {
        "text": text,
        "model_id": "eleven_multilingual_v2",
        "voice_settings": {"stability": 0.5, "similarity_boost": 0.75},
    }
    response = requests.post(url, json=payload, headers=headers, timeout=120)
    response.raise_for_status()
    with open(output_path, "wb") as f:
        f.write(response.content)
    return output_path

def _synthesize_with_gtts(text: str, lang_code: str, output_path: str) -> str:
    """gTTS with retries — its underlying HTTP calls have no timeout by default."""
    from gtts import gTTS
    import time

    last_err = None
    for attempt in range(3):
        try:
            tts = gTTS(text=text, lang=lang_code, slow=False, timeout=30)
            tts.save(output_path)
            return output_path
        except Exception as e:
            last_err = e
            logger.warning("gTTS attempt %d failed: %s", attempt + 1, e)
            time.sleep(3)
    raise RuntimeError(f"gTTS failed after 3 attempts: {last_err}")

def synthesize_speech(
    text: str,
    lang_code: str,
    output_path: str,
    elevenlabs_voice_id: Optional[str] = None,
    provider: Optional[str] = None,
) -> dict:
    """
    Top-level synthesis with explicit provider selection.
    provider: 'local_sapi' | 'elevenlabs' | 'gtts' | None(auto).
    Auto prefers local offline SAPI for supported languages; never auto-calls
    ElevenLabs (quota/key safety) unless provider is explicitly 'elevenlabs'.
    """
    engine_used = None
    requested = (provider or "").strip().lower() or None

    def _try_sapi():
        if os.name == "nt":
            synthesize_with_windows_sapi(text, lang_code, output_path)
            return "windows-sapi"
        synthesize_with_espeak(text, lang_code, output_path)
        return "espeak-local"

    def _try_eleven():
        if not ELEVENLABS_API_KEY:
            raise RuntimeError("ElevenLabs API key not configured")
        synthesize_with_elevenlabs(text, output_path, voice_id=elevenlabs_voice_id)
        return "elevenlabs"

    def _try_gtts():
        _synthesize_with_gtts(text, lang_code, output_path)
        return "gtts"

    if requested == "elevenlabs":
        engine_used = _try_eleven()
        return {"output_path": output_path, "engine_used": engine_used}
    if requested == "gtts":
        engine_used = _try_gtts()
        return {"output_path": output_path, "engine_used": engine_used}
    if requested == "local_sapi":
        engine_used = _try_sapi()
        return {"output_path": output_path, "engine_used": engine_used}

    # Auto: prefer local offline SAPI when language is supported.
    if _select_sapi_voice(lang_code) is not None:
        try:
            engine_used = _try_sapi()
            return {"output_path": output_path, "engine_used": engine_used}
        except Exception as e:
            logger.exception("Local SAPI TTS failed: %s", e)
            # fall through to gTTS only as last resort

    # No SAPI support for this language. Do not auto-call ElevenLabs.
    try:
        engine_used = _try_gtts()
    except Exception as e:
        supported = sorted(_SAPI_LANG_TO_CULTURE.keys())
        raise RuntimeError(
            f"No offline local TTS voice available for language '{lang_code}'. "
            f"Local SAPI supports: {supported}. gTTS fallback also failed: {e}"
        ) from e

    return {"output_path": output_path, "engine_used": engine_used}

def allowed_audio_file(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_AUDIO_EXTENSIONS