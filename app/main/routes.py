from flask import Blueprint, render_template, redirect, url_for, request, flash, current_app, jsonify, session, make_response
from flask_login import login_required, current_user
from flask_babel import gettext as _, lazy_gettext as _l
from sqlalchemy import func
from app.auth.forms import MIN_PASSWORD_LENGTH
from app.admin.routes import admin_required
from sqlalchemy.exc import IntegrityError
import json
import os
from pathlib import Path
from urllib.parse import urlparse

from models import User, Job
from extensions import db
from config import user_dir
from utils import ensure_utc, job_status_label

main_bp = Blueprint("main", __name__)




def _safe_next_url_local(next_url):
    """Return a safe local redirect URL (no external netloc)."""
    if not next_url:
        return url_for('main.index')
    parsed = urlparse(next_url)
    # allow relative URLs only
    if parsed.scheme or parsed.netloc:
        # allow same-host absolute URLs (rare) by stripping to path
        try:
            # if it's same host, keep path
            from flask import request as _req
            host = _req.host
            if parsed.netloc and parsed.netloc == host:
                path = parsed.path or '/'
                if parsed.query:
                    path += '?' + parsed.query
                return path
        except Exception:
            pass
        return url_for('main.index')
    # relative path; ensure it starts with /
    if not next_url.startswith('/'):
        return url_for('main.index')
    return next_url

# ---------------------------------------------------------------------------
# Workflow automation templates (single source of truth: the JSON files that
# the Auto-Edit Video tool actually loads).
# ---------------------------------------------------------------------------
WORKFLOW_TEMPLATE_DIR = Path(__file__).resolve().parents[1] / "tools" / "templates"
WORKFLOW_TEMPLATE_ORDER = ["cinematic", "social_short", "podcast_highlights", "slideshow", "custom"]


def load_workflow_templates():
    """Read the real edit templates and expose only what the landing previews."""
    templates = []
    for key in WORKFLOW_TEMPLATE_ORDER:
        path = WORKFLOW_TEMPLATE_DIR / f"{key}.json"
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        transition = data.get("transition") or {}
        grade = data.get("color_grade") or {}
        text_style = data.get("text_style") or {}
        resolution = data.get("resolution") or []
        templates.append({
            "key": key,
            "name": data.get("name", key.replace("_", " ").title()),
            "aspect": data.get("aspect_ratio", "16:9"),
            "resolution": "×".join(str(n) for n in resolution) if resolution else "auto",
            "transition": transition.get("type", "none"),
            "transition_duration": transition.get("duration", 0),
            "ducking": data.get("audio_ducking_level", 0),
            "contrast": grade.get("contrast", 1),
            "saturation": grade.get("saturation", 1),
            "brightness": grade.get("brightness", 0),
            "caption_size": text_style.get("size", 48),
            "caption_color": text_style.get("color", "white"),
            "caption_position": text_style.get("position", "bottom"),
        })
    return templates


TOOLS = [
    {"slug": "video-downloader", "name": _l("Video Downloader"), "icon": "bi-cloud-arrow-down", "desc": _l("Download videos from YouTube, Facebook & TikTok via yt-dlp, with live progress.")},
    {"slug": "speech-to-text", "name": _l("Speech to Text"), "icon": "bi-mic", "desc": _l("Upload an audio file and get an automatic transcription."), "ai": True},
    {"slug": "video-to-frames", "name": _l("Video to Frames"), "icon": "bi-film", "desc": _l("Extract frames from a video and download them as a ZIP.")},
    {"slug": "pdf-to-word", "name": _l("PDF to Word"), "icon": "bi-file-earmark-word", "desc": _l("Convert a PDF document into an editable Word (.docx) file.")},
    {"slug": "images-to-video", "name": _l("Images to Video"), "icon": "bi-images", "desc": _l("Turn a folder of images into a slideshow video, with optional background music."), "ai": True},
    {"slug": "qr-code", "name": _l("QR Code Generator"), "icon": "bi-qr-code", "desc": _l("Generate and download a QR code from any text or URL — instantly.")},
    {"slug": "text-to-speech", "name": _l("Text to Speech"), "icon": "bi-volume-up", "desc": _l("Convert typed or pasted text into an MP3 voice file using gTTS."), "ai": True},
    {"slug": "background-remover", "name": _l("AI Background Remover"), "icon": "bi-person-bounding-box", "desc": _l("Cut a photo's subject out from its background automatically, using an on-device AI model."), "ai": True},
    {"slug": "background-replacer", "name": _l("AI Background Replacer"), "icon": "bi-image", "desc": _l("Extract a subject and composite it onto a new background, with a soft shadow and lighting match."), "ai": True},
    {"slug": "photo-repair", "name": _l("Photo Repair"), "icon": "bi-image-alt", "desc": _l("Denoise, restore contrast, and sharpen an old or damaged photo — colors preserved."), "ai": True},
    {"slug": "audio-remover", "name": _l("Remove / Replace Audio"), "icon": "bi-mic-mute", "desc": _l("Strip a video's audio track, or swap it for your own MP3/WAV.")},
    {"slug": "video-enhancer", "name": _l("Video Enhancer"), "icon": "bi-magic", "desc": _l("Denoise, sharpen, resize, and smooth the motion of a video, up to 1080p."), "ai": True},
    {"slug": "speech-translator", "name": _l("Speech Translator"), "icon": "bi-translate", "desc": _l("Translate spoken audio into natural-sounding speech in any language."), "ai": True},
    {"slug": "combine-pdf", "name": _l("Combine to PDF"), "icon": "bi-file-pdf", "desc": _l("Merge images, videos, text files, and existing PDFs into one ordered PDF document.")},
    {"slug": "video-speech-translator", "name": _l("Video Speech Translator"), "icon": "bi-file-play", "desc": _l("Translate the spoken audio of a video into another language with dubbed speech and optional subtitles."), "ai": True},
    {"slug": "auto-edit-video", "name": _l("Auto-Edit Video"), "icon": "bi-scissors", "desc": _l("Automatically edit raw footage into a polished video with AI-trimming, transitions, captions, and multiple export formats."), "ai": True},
]

# ---- Single source of truth: category + actual Job.tool name ----
# Avoid duplicating category definitions across Python and Jinja, and avoid
# guessing which recorded jobs map to which tool.
_TOOL_CATEGORY = {
    "video-downloader": "Video", "video-to-frames": "Video", "images-to-video": "Video",
    "video-enhancer": "Video", "video-speech-translator": "Video", "auto-edit-video": "Video",
    "speech-to-text": "Audio", "text-to-speech": "Audio", "audio-remover": "Audio", "speech-translator": "Audio",
    "background-remover": "Image", "background-replacer": "Image", "photo-repair": "Image",
    "pdf-to-word": "Document", "qr-code": "Document", "combine-pdf": "Document",
}
_TOOL_CATEGORY_LABEL = {
    "Video": _l("Video"), "Audio": _l("Audio"), "Image": _l("Image"), "Document": _l("Document"),
}
_TOOL_JOB_NAME = {
    "video-downloader": "video_download", "speech-to-text": "speech_to_text", "video-to-frames": "video_to_frames",
    "pdf-to-word": "pdf_to_word", "images-to-video": "images_to_video", "qr-code": "qr_code",
    "text-to-speech": "text_to_speech", "background-remover": "background_remover", "background-replacer": "background_replacer",
    "photo-repair": "photo_repair", "audio-remover": "audio_remover", "video-enhancer": "video_enhancer",
    "speech-translator": "speech-translator", "combine-pdf": "combine_pdf",
    "video-speech-translator": "video_speech_translator", "auto-edit-video": "auto_edit_video",
}
_TOOL_BENEFIT = {
    "video-downloader": _l("Save videos from YouTube, Facebook and TikTok."),
    "speech-to-text": _l("Turn voice notes and audio into text."),
    "video-to-frames": _l("Pull still frames out of any clip."),
    "pdf-to-word": _l("Make a PDF editable as a Word document."),
    "images-to-video": _l("Turn a folder of images into a slideshow."),
    "qr-code": _l("Generate a QR code from any text or link."),
    "text-to-speech": _l("Read text aloud as an MP3 voice file."),
    "background-remover": _l("Cut the subject out of a photo."),
    "background-replacer": _l("Swap a photo's background in one step."),
    "photo-repair": _l("Restore, denoise and sharpen old photos."),
    "audio-remover": _l("Strip or replace a video's audio track."),
    "video-enhancer": _l("Upscale and smooth rough footage."),
    "speech-translator": _l("Translate speech into another language."),
    "combine-pdf": _l("Merge files into one ordered PDF."),
    "video-speech-translator": _l("Dub a video into another language."),
    "auto-edit-video": _l("Turn raw footage into a polished edit."),
}
for _t in TOOLS:
    _cat = _TOOL_CATEGORY.get(_t["slug"], "Document")
    _t.setdefault("category", _cat)
    _t.setdefault("category_label", _TOOL_CATEGORY_LABEL.get(_cat, _cat))
    _t.setdefault("job_tool", _TOOL_JOB_NAME.get(_t["slug"], _t["slug"]))
    _t.setdefault("benefit", _TOOL_BENEFIT.get(_t["slug"], _t["desc"]))

# ---- Single source of truth: per-tool metadata (verified against actual backend) ----
# NOTHING invented. `max_upload_size` = per-tool server enforcement where it exists;
# otherwise "unknown" + GLOBAL request cap applies (`MAX_CONTENT_LENGTH`, default 500 MB,
# `MAX_CONTENT_LENGTH_MB`). Per-tool `max_upload_size` is NOT a guess.
TOOL_META = {
    "video-downloader": {"accepted_inputs": _l("A YouTube, Facebook, TikTok, or other yt-dlp link"), "formats": _l("URL — no file upload"), "max_upload_size": _l("No upload limit; the link must be publicly reachable"), "multiple": False, "output": _l("MP4 video or MP3 audio"), "processing": _l("Background job with live progress"), "limitations": _l("Needs internet access. Private or age-restricted videos may require cookies. Up to 10 downloads per minute.")},
    "speech-to-text": {"accepted_inputs": _l("Audio file"), "formats": _l("MP3, WAV, M4A, OGG, FLAC, AAC, WMA, AIFF, ALAC, OPUS, MP4"), "max_upload_size": _l("Up to the site-wide upload limit"), "multiple": False, "output": _l("Text transcript (.txt)"), "processing": _l("AI transcription in the background"), "limitations": _l("Clear speech transcribes best. Long files take longer and hold a worker slot.")},
    "video-to-frames": {"accepted_inputs": _l("Video file"), "formats": _l("MP4, MOV, MKV, AVI, WEBM"), "max_upload_size": _l("Up to the site-wide upload limit"), "multiple": False, "output": _l("ZIP of PNG frames"), "processing": _l("Background job"), "limitations": _l("Long videos produce large ZIPs. The frame rate controls how many frames are extracted.")},
    "pdf-to-word": {"accepted_inputs": _l("PDF document"), "formats": _l("PDF"), "max_upload_size": _l("500 MB per file, plus the site-wide request limit"), "multiple": False, "output": _l("Word document (.docx)"), "processing": _l("Background job"), "limitations": _l("Scanned pages need OCR and may be less accurate. Complex layouts can shift slightly.")},
    "images-to-video": {"accepted_inputs": _l("2 or more images, with optional music or voice"), "formats": _l("Images PNG, JPG, JPEG, WEBP, BMP; audio MP3, WAV, M4A, OGG, FLAC"), "max_upload_size": _l("Up to the site-wide upload limit"), "multiple": True, "output": _l("MP4 slideshow video"), "processing": _l("Background job"), "limitations": _l("Images play in the order shown. Optional AI motion and voiceover add processing time.")},
    "qr-code": {"accepted_inputs": _l("Text or a URL"), "formats": _l("Text — no file upload"), "max_upload_size": _l("No upload limit"), "multiple": False, "output": _l("PNG image"), "processing": _l("Instant"), "limitations": _l("Shorter content scans more reliably. Very long content produces a denser code.")},
    "text-to-speech": {"accepted_inputs": _l("Text"), "formats": _l("Text — no file upload"), "max_upload_size": _l("Up to 5,000 characters"), "multiple": False, "output": _l("MP3 audio"), "processing": _l("Instant"), "limitations": _l("Google Text-to-Speech handles pronunciation. Long text takes a few seconds.")},
    "background-remover": {"accepted_inputs": _l("Photo"), "formats": _l("PNG, JPG, JPEG, WEBP, BMP"), "max_upload_size": _l("Up to the site-wide upload limit"), "multiple": False, "output": _l("PNG with a transparent background"), "processing": _l("AI processing in the background"), "limitations": _l("A clear subject works best. Fine hair and semi-transparent edges may need a touch-up.")},
    "background-replacer": {"accepted_inputs": _l("Subject photo and a background image"), "formats": _l("PNG, JPG, JPEG, WEBP, BMP"), "max_upload_size": _l("Up to the site-wide upload limit"), "multiple": True, "output": _l("Composited PNG image"), "processing": _l("AI processing in the background"), "limitations": _l("Two files are required. Lighting direction helps the subject blend into the scene. Up to 10 runs per minute.")},
    "photo-repair": {"accepted_inputs": _l("Photo"), "formats": _l("PNG, JPG, JPEG, WEBP, BMP"), "max_upload_size": _l("Up to the site-wide upload limit"), "multiple": False, "output": _l("Restored image"), "processing": _l("AI processing in the background"), "limitations": _l("Best for mild noise, fading, and blur. It restores detail; it cannot invent missing content.")},
    "audio-remover": {"accepted_inputs": _l("Video, with optional replacement audio"), "formats": _l("Video MP4, MOV, MKV, AVI, WEBM; audio MP3, WAV, M4A, OGG, FLAC, AAC, WMA, AIFF, ALAC, OPUS, MP4"), "max_upload_size": _l("Up to the site-wide upload limit"), "multiple": True, "output": _l("Video with audio removed or replaced"), "processing": _l("Background job"), "limitations": _l("Leave the audio field empty to mute the video. Up to 10 runs per minute.")},
    "video-enhancer": {"accepted_inputs": _l("Video"), "formats": _l("MP4, MOV, MKV, AVI, WEBM"), "max_upload_size": _l("Up to the site-wide upload limit"), "multiple": False, "output": _l("Enhanced video, up to 1080p"), "processing": _l("AI processing in the background (heavy)"), "limitations": _l("Choose only the enhancements you need; each pass adds time. Up to 6 runs per minute.")},
    "speech-translator": {"accepted_inputs": _l("Audio file"), "formats": _l("MP3, WAV, M4A, OGG, FLAC"), "max_upload_size": _l("50 MB per file"), "multiple": False, "output": _l("Translated speech (MP3)"), "processing": _l("AI transcription and translation in the background"), "limitations": _l("Up to 5,000 characters of speech per run. Translation quality depends on the source audio.")},
    "combine-pdf": {"accepted_inputs": _l("Images, videos, text files, or PDFs"), "formats": _l("Images PNG, JPG, JPEG, WEBP, BMP, GIF; video MP4, MOV, AVI, MKV; text TXT, MD, CSV, JSON; PDF"), "max_upload_size": _l("Up to the site-wide upload limit"), "multiple": True, "output": _l("One combined PDF"), "processing": _l("Background job"), "limitations": _l("Files combine in the listed order. Page size, orientation, headers, footers, and page numbers are configurable. Up to 10 runs per minute.")},
    "video-speech-translator": {"accepted_inputs": _l("Video"), "formats": _l("MP4, MOV, MKV, AVI, WEBM"), "max_upload_size": _l("Up to the site-wide upload limit"), "multiple": False, "output": _l("Dubbed video, with optional subtitles"), "processing": _l("AI transcription and translation in the background"), "limitations": _l("Dubbing replaces speech, not background audio. Subtitles are optional. Up to 6 runs per minute.")},
    "auto-edit-video": {"accepted_inputs": _l("Video clips, optional music, optional template"), "formats": _l("Video MP4, MOV, MKV, AVI, WEBM; music MP3, WAV, M4A, OGG, FLAC, AAC, WMA, AIFF, ALAC, OPUS, MP4; template JSON"), "max_upload_size": _l("Up to the site-wide upload limit"), "multiple": True, "output": _l("Edited video in multiple formats"), "processing": _l("AI editing in the background (heavy)"), "limitations": _l("Trims, captions, and auto-highlights are generated automatically. Up to 4 runs per minute.")},
}
TOOL_WORKFLOW = {
    "video-downloader": [_l("Paste a link"), _l("Choose video or audio"), _l("Download the file")],
    "speech-to-text": [_l("Upload audio"), _l("Pick a language"), _l("Copy the transcript")],
    "video-to-frames": [_l("Upload video"), _l("Set frame rate"), _l("Download ZIP")],
    "pdf-to-word": [_l("Upload PDF"), _l("Convert"), _l("Download .docx")],
    "images-to-video": [_l("Add images"), _l("Set timing and music"), _l("Render video")],
    "qr-code": [_l("Enter text or URL"), _l("Generate"), _l("Download PNG")],
    "text-to-speech": [_l("Enter text"), _l("Choose voice and speed"), _l("Download MP3")],
    "background-remover": [_l("Upload a photo"), _l("Remove background"), _l("Download PNG")],
    "background-replacer": [_l("Upload subject and background"), _l("Match the lighting"), _l("Download image")],
    "photo-repair": [_l("Upload a photo"), _l("Repair"), _l("Download image")],
    "audio-remover": [_l("Upload video"), _l("Remove or replace audio"), _l("Download video")],
    "video-enhancer": [_l("Upload video"), _l("Choose enhancements"), _l("Download video")],
    "speech-translator": [_l("Upload audio"), _l("Choose target language"), _l("Download speech")],
    "combine-pdf": [_l("Add files"), _l("Arrange and set options"), _l("Build PDF")],
    "video-speech-translator": [_l("Upload video"), _l("Choose target language"), _l("Download dubbed video")],
    "auto-edit-video": [_l("Add clips"), _l("Pick a style"), _l("Export video")],
}

TOOL_TIMEOUTS = {
    "qr-code": 60, "text-to-speech": 180, "video-downloader": 900, "speech-to-text": 1800,
    "video-to-frames": 1800, "pdf-to-word": 900, "images-to-video": 1800, "background-remover": 900,
    "background-replacer": 900, "photo-repair": 900, "audio-remover": 900, "video-enhancer": 3600,
    "speech-translator": 1800, "combine-pdf": 1200, "video-speech-translator": 3600, "auto-edit-video": 3600,
}

for _t in TOOLS:
    _meta = TOOL_META.get(_t["slug"], {})
    _t["metadata"] = {
        "accepted_inputs": _meta.get("accepted_inputs", _l("unknown")),
        "formats": _meta.get("formats", _l("unknown")),
        "max_upload_size": _meta.get("max_upload_size", _l("unknown; global request cap applies")),
        "multiple": _meta.get("multiple", False),
        "output": _meta.get("output", _l("unknown")),
        "processing": _meta.get("processing", _l("unknown")),
        "limitations": _meta.get("limitations", ""),
        "workflow": TOOL_WORKFLOW.get(_t["slug"], [_l("Add your input"), _l("Run the tool"), _l("Download the result")]),
        "timeout_seconds": TOOL_TIMEOUTS.get(_t["slug"], 900),
    }


def _safe_next_url_local(next_url):
    """Return a safe local redirect URL (no external netloc)."""
    if not next_url:
        return url_for('main.index')
    parsed = urlparse(next_url)
    if parsed.scheme or parsed.netloc:
        try:
            host = request.host
            if parsed.netloc and parsed.netloc == host:
                path = parsed.path or '/'
                if parsed.query:
                    path += '?' + parsed.query
                return path
        except Exception:
            pass
        return url_for('main.index')
    if not next_url.startswith('/'):
        return url_for('main.index')
    return next_url


@main_bp.route('/set-language', methods=['POST'])
def set_language():
    lang = (request.form.get('lang') or '').strip().lower()
    supported = current_app.config.get('BABEL_SUPPORTED_LOCALES', ['en'])
    if lang not in supported:
        lang = current_app.config.get('BABEL_DEFAULT_LOCALE', 'en')
    session['lang'] = lang
    if current_user.is_authenticated:
        if getattr(current_user, 'preferred_language', None) != lang:
            current_user.preferred_language = lang
            try:
                db.session.commit()
            except Exception:
                db.session.rollback()
                current_app.logger.warning('Failed to persist preferred_language for user %s', current_user.id)
    next_url = request.form.get('next') or request.referrer or ''
    next_url = _safe_next_url_local(next_url)
    resp = make_response(redirect(next_url))
    secure = bool(current_app.config.get('SESSION_COOKIE_SECURE'))
    resp.set_cookie('lang', lang, max_age=60 * 60 * 24 * 365, samesite='Lax', secure=secure, httponly=False, path='/')
    return resp

# ----- Search -----
@main_bp.route('/search')
def search():
    query = request.args.get('q', '').strip()
    category = request.args.get('category', 'All').strip() or 'All'
    categories = ['All'] + sorted({t.get('category', 'Other') for t in TOOLS})
    if category not in categories:
        category = 'All'

    results = list(TOOLS)
    if category != 'All':
        results = [t for t in results if t.get('category') == category]
    if query:
        lower_q = query.lower()
        results = [t for t in results if lower_q in t['name'].lower() or lower_q in t['desc'].lower() or lower_q in t.get('category','').lower()]

    return render_template(
        'main/search.html',
        query=query,
        results=results,
        categories=categories,
        active_category=category,
        total_tools=len(TOOLS),
    )


@main_bp.route('/api/command-search')
@login_required
def command_search():
    q = (request.args.get('q') or '').strip().lower()[:80]
    items = []

    def add(item):
        if len(items) < 20:
            items.append(item)

    pages = [
        {"label": _("Overview"), "kind": _("Page"), "url": url_for('main.dashboard'), "desc": _("Workspace dashboard"), "icon": "bi-grid-1x2"},
        {"label": _("All Tools"), "kind": _("Page"), "url": url_for('main.search'), "desc": _("Browse the full tool catalog"), "icon": "bi-tools"},
        {"label": _("Active Jobs"), "kind": _("Page"), "url": url_for('tools.active_jobs'), "desc": _("Monitor running and queued jobs"), "icon": "bi-activity"},
        {"label": _("Job History"), "kind": _("Page"), "url": url_for('tools.history'), "desc": _("View completed and past jobs"), "icon": "bi-clock-history"},
        {"label": _("Profile"), "kind": _("Page"), "url": url_for('main.profile'), "desc": _("Manage your account"), "icon": "bi-person"},
        {"label": _("Settings"), "kind": _("Page"), "url": url_for('main.settings'), "desc": _("Workspace preferences"), "icon": "bi-gear"},
    ]
    if current_user.is_admin:
        pages.extend([
            {"label": _("Admin Dashboard"), "kind": _("Admin"), "url": url_for('admin.dashboard'), "desc": _("System overview"), "icon": "bi-speedometer2"},
            {"label": _("Admin Users"), "kind": _("Admin"), "url": url_for('admin.users'), "desc": _("Manage users"), "icon": "bi-people"},
            {"label": _("Admin Jobs"), "kind": _("Admin"), "url": url_for('admin.jobs'), "desc": _("All system jobs"), "icon": "bi-briefcase"},
            {"label": _("System Info"), "kind": _("Admin"), "url": url_for('admin.system_info'), "desc": _("Runtime and system details"), "icon": "bi-hdd-network"},
        ])

    for p in pages:
        hay = (str(p['label']) + ' ' + str(p['desc']) + ' ' + str(p['kind'])).lower()
        if not q or q in hay:
            add({k: (str(v) if k in ('label','kind','desc') else v) for k,v in p.items()})

    for t in TOOLS:
        label = str(t['name'])
        desc = str(t['desc'])
        cat = str(t.get('category_label', t.get('category','')))
        hay = (label + ' ' + desc + ' ' + cat + ' ' + t['slug']).lower()
        if not q or q in hay:
            add({
                "label": label,
                "kind": _("Tool"),
                "url": url_for('tools.tool_page', slug=t['slug']),
                "desc": desc,
                "icon": t.get('icon', 'bi-tools'),
                "meta": cat,
            })

    if q:
        like = f"%{q}%"
        jobs = (Job.query.filter_by(user_id=current_user.id)
                .filter((Job.input_label.ilike(like)) | (Job.tool.ilike(like)) | (Job.status.ilike(like)))
                .order_by(Job.created_at.desc()).limit(6).all())
        for j in jobs:
            name = (j.tool or 'job').replace('_', ' ').replace('-', ' ').title()
            add({
                "label": f"{name} #{j.id}",
                "kind": _("Job"),
                "url": url_for('tools.job_view', job_id=j.id),
                "desc": (j.input_label or _("No input label"))[:80],
                "icon": "bi-clock-history",
                "meta": str(job_status_label(j.status)),
            })

    return jsonify({"items": items})

# ----- Static pages -----
@main_bp.route("/about")
def about():
    return render_template("main/about.html", tools=TOOLS)

@main_bp.route("/contact")
def contact():
    return render_template("main/page.html", title="Contact", content="Contact us...", kind="contact")

@main_bp.route("/terms")
def terms():
    return render_template("main/page.html", title="Terms", content="Terms of Service...", kind="legal")

@main_bp.route("/privacy")
def privacy():
    return render_template("main/page.html", title="Privacy", content="Privacy Policy...", kind="legal")

# ----- User account pages -----
@main_bp.route("/profile", methods=['GET', 'POST'])
@login_required
def profile():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        email = request.form.get('email', '').strip()
        current_password = request.form.get('current_password', '').strip()
        new_password = request.form.get('password', '').strip()
        confirm_password = request.form.get('confirm_password', '').strip()

        if not username or not email:
            flash(_('Username and email are required.'), 'danger')
            return redirect(url_for('main.profile'))

        # Verify current password before any changes (defense in depth)
        if not current_password or not current_user.check_password(current_password):
            flash(_('Current password is required and must be correct.'), 'danger')
            return redirect(url_for('main.profile'))

        # Check if username/email already taken by another user
        existing = User.query.filter(
            (User.username == username) | (User.email == email),
            User.id != current_user.id
        ).first()
        if existing:
            flash(_('Username or email already in use.'), 'danger')
            return redirect(url_for('main.profile'))

        # Apply changes
        current_user.username = username
        current_user.email = email

        if new_password:
            # Use the shared constant from forms.py
            if len(new_password) < MIN_PASSWORD_LENGTH:
                flash(_('Password must be at least %(num)s characters.', num=MIN_PASSWORD_LENGTH), 'danger')
                return redirect(url_for('main.profile'))
            if new_password != confirm_password:
                flash(_('Passwords do not match.'), 'danger')
                return redirect(url_for('main.profile'))
            current_user.set_password(new_password)

        # Atomic commit with uniqueness check
        try:
            db.session.commit()
            flash('Profile updated successfully!', 'success')
        except IntegrityError:
            db.session.rollback()
            flash('Username or email already taken (race condition). Please try again.', 'danger')

        return redirect(url_for('main.profile'))

    return render_template('main/profile.html', user=current_user)


@main_bp.route("/orders")
@login_required
def orders():
    # Redirect to the actual job history page
    return redirect(url_for('tools.history'))

@main_bp.route("/settings")
@login_required
def settings():
    return render_template("main/settings.html")

# ----- Landing & Dashboard -----
@main_bp.route("/")
def index():
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))
    return render_template("main/landing.html", tools=TOOLS, workflow_templates=load_workflow_templates())

def _dashboard_metrics(user_id):
    """Real workspace metrics for the V3 dashboard.

    Definitions (kept explicit so the UI is truthful):
    - available_tools: registered tools in the TOOLS catalog.
    - completed_today: jobs with status=success whose updated_at falls on the
      current UTC calendar day (timestamps are stored as UTC).
    - active_jobs: jobs currently pending/running/cancelling.
    - needs_attention: failed jobs (actionable: can be retried/re-run).
    """
    from datetime import datetime, timedelta, timezone

    now_utc = datetime.now(timezone.utc).replace(tzinfo=None)
    day_start = datetime(now_utc.year, now_utc.month, now_utc.day)
    day_end = day_start + timedelta(days=1)

    status_counts = dict(
        db.session.query(Job.status, func.count(Job.id))
        .filter_by(user_id=user_id)
        .group_by(Job.status)
        .all()
    )
    active_statuses = ("pending", "running", "cancelling")
    active_jobs_count = sum(status_counts.get(s, 0) for s in active_statuses)
    completed_today = (
        Job.query.filter_by(user_id=user_id, status="success")
        .filter(Job.updated_at >= day_start, Job.updated_at < day_end)
        .count()
    )
    needs_attention = status_counts.get("failure", 0)
    return {
        "available_tools": len(TOOLS),
        "completed_today": completed_today,
        "active_jobs": active_jobs_count,
        "needs_attention": needs_attention,
        "completed_today_label": "Completed today (UTC)",
    }


@main_bp.route("/dashboard")
@login_required
def dashboard():
    # Recent jobs (limit 15)
    recent_jobs = (
        Job.query.filter_by(user_id=current_user.id)
        .order_by(Job.created_at.desc())
        .limit(15)
        .all()
    )

    # Aggregate job counts in one query (instead of three separate `.count()`)
    status_counts = (
        db.session.query(Job.status, func.count(Job.id))
        .filter_by(user_id=current_user.id)
        .group_by(Job.status)
        .all()
    )
    job_counts = {status: count for status, count in status_counts}
    total_jobs = sum(job_counts.values())
    completed_jobs = job_counts.get("success", 0)
    failed_jobs = job_counts.get("failure", 0)

    # Storage usage (real on-disk) - O(number of files) per request.
    storage_bytes = 0
    user_root = user_dir(current_app.config["STORAGE_ROOT"], current_user.id)
    for dirpath, _dirnames, filenames in os.walk(user_root):
        for fname in filenames:
            try:
                storage_bytes += os.path.getsize(os.path.join(dirpath, fname))
            except OSError:
                pass

    stats = {
        "total_jobs": total_jobs,
        "completed_jobs": completed_jobs,
        "failed_jobs": failed_jobs,
        "storage_mb": round(storage_bytes / (1024 * 1024), 1),
    }

    # Frequently used tools: real usage counts mapped back to the tool registry.
    usage_rows = (
        db.session.query(Job.tool, func.count(Job.id))
        .filter_by(user_id=current_user.id)
        .group_by(Job.tool)
        .order_by(func.count(Job.id).desc())
        .all()
    )
    _by_job_name = {t["job_tool"]: t for t in TOOLS}
    frequent_tools = [_by_job_name[name] for name, _count in usage_rows if name in _by_job_name][:4]
    frequent_is_usage = bool(frequent_tools)
    if not frequent_tools:
        frequent_tools = TOOLS[:4]

    active_jobs = (
        Job.query.filter_by(user_id=current_user.id)
        .filter(Job.status.in_(("pending", "running", "cancelling")))
        .order_by(Job.updated_at.desc())
        .limit(8)
        .all()
    )
    # Queue position for pending jobs (real, per-user FIFO by created_at).
    pending_ids = [j.id for j in active_jobs if j.status == "pending"]
    queue_pos = {}
    if pending_ids:
        pending_rows = (
            Job.query.filter_by(user_id=current_user.id, status="pending")
            .order_by(Job.created_at.asc()).with_entities(Job.id).all()
        )
        for idx, (jid,) in enumerate(pending_rows, start=1):
            if jid in pending_ids:
                queue_pos[jid] = idx

    recent_completed = [
        j for j in recent_jobs if j.status in ("success", "failure", "cancelled")
    ][:3]
    metrics = _dashboard_metrics(current_user.id)

    def _rel_time(dt):
        if not dt:
            return ""
        from datetime import datetime, timezone
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        val = dt.replace(tzinfo=None) if hasattr(dt, 'tzinfo') else dt
        secs = max(0, int((now - val).total_seconds()))
        if secs < 60:
            return "just now"
        if secs < 3600:
            return f"{secs // 60} min ago"
        if secs < 86400:
            return f"{secs // 3600} hr ago"
        if secs < 172800:
            return "yesterday"
        return f"{secs // 86400} days ago"

    tool_categories = ["All Tools", "Video", "Audio", "Images", "Documents"]

    return render_template(
        "main/dashboard.html",
        tools=TOOLS,
        jobs=recent_jobs,
        active_jobs=active_jobs,
        recent_completed=recent_completed,
        stats=stats,
        metrics=metrics,
        frequent_tools=frequent_tools,
        frequent_is_usage=frequent_is_usage,
        queue_pos=queue_pos,
        rel_time=_rel_time,
        tool_categories=tool_categories,
        total_tools=len(TOOLS),
    )

@main_bp.route("/_debug/redis-url")
@login_required
@admin_required
def _debug_redis_url():
    import os
    import re
    broker = os.environ.get("CELERY_BROKER_URL", "NOT SET")
    backend = os.environ.get("CELERY_RESULT_BACKEND", "NOT SET")
    masked_broker = re.sub(r':[^@]+@', ':***@', broker)
    masked_backend = re.sub(r':[^@]+@', ':***@', backend)
    return f"<pre>BROKER: {masked_broker}\nBACKEND: {masked_backend}</pre>"


def _required_celery_queues(celery_app=None):
    """Derive required Celery queues from actual routing/default config.

    Source of truth: Celery task_routes + task_default_queue. Optional
    CELERY_REQUIRED_QUEUES (comma-separated) can extend/override deployment needs.
    """
    queues = set()
    conf = getattr(celery_app, "conf", None)
    if conf is not None:
        default_q = getattr(conf, "task_default_queue", None) or "light"
        queues.add(str(default_q))
        routes = getattr(conf, "task_routes", None) or {}
        for value in routes.values():
            if isinstance(value, dict):
                q = value.get("queue")
                if q:
                    queues.add(str(q))
            elif isinstance(value, str) and value:
                queues.add(value)
    if not queues:
        queues.update({"light", "heavy", "whisper"})

    configured = (current_app.config.get("CELERY_REQUIRED_QUEUES") or os.environ.get("CELERY_REQUIRED_QUEUES", "")).strip()
    if configured:
        queues.update({q.strip() for q in configured.split(",") if q.strip()})
    return sorted(queues)


def _inspect_celery_queue_coverage(celery_app, required_queues, timeout=1.0):
    """Inspect worker queue subscriptions. Never raises raw broker/worker details."""
    coverage = {
        "required_queues": list(required_queues),
        "workers_responding": False,
        "workers_checked": 0,
        "subscribed_queues": {q: False for q in required_queues},
        "missing_queues": list(required_queues),
        "ok": False,
        "error": None,
    }
    try:
        inspector = celery_app.control.inspect(timeout=timeout)
        active_queues = inspector.active_queues() if inspector else None
        if not active_queues:
            coverage["error"] = "no_workers"
            return coverage

        coverage["workers_responding"] = True
        coverage["workers_checked"] = len(active_queues)
        subscribed = set()
        for _worker_name, queues in active_queues.items():
            for queue in (queues or []):
                name = queue.get("name") if isinstance(queue, dict) else None
                if name:
                    subscribed.add(str(name))

        for q in required_queues:
            coverage["subscribed_queues"][q] = q in subscribed
        coverage["missing_queues"] = [q for q in required_queues if q not in subscribed]
        coverage["ok"] = len(coverage["missing_queues"]) == 0
        return coverage
    except Exception:
        coverage["error"] = "inspection_failed"
        return coverage


@main_bp.route("/healthz")
def healthz():
    """
    Liveness endpoint: Flask process is alive and can respond.

    Reports dependency/worker state for operators, but does not claim background
    processing is ready when required queues are missing.
    """
    from flask import jsonify
    import shutil

    status = {
        "status": "alive",
        "db": "ok",
        "redis": "ok",
        "ffmpeg": "ok" if shutil.which("ffmpeg") else "not found",
        "ffprobe": "ok" if shutil.which("ffprobe") else "not found",
        "worker_status": "unknown",
        "queues": {},
    }

    try:
        db.session.execute(db.text("SELECT 1"))
    except Exception:
        status["db"] = "error"

    try:
        from redis import Redis
        broker_url = current_app.config.get("CELERY_BROKER_URL", "redis://localhost:6379/0")
        r = Redis.from_url(broker_url, socket_connect_timeout=1, socket_timeout=1)
        r.ping()
    except Exception:
        status["redis"] = "error"

    try:
        from extensions import celery as celery_app
        required = _required_celery_queues(celery_app)
        coverage = _inspect_celery_queue_coverage(celery_app, required, timeout=1.0)
        status["queues"] = {
            "required": coverage["required_queues"],
            "subscribed": coverage["subscribed_queues"],
            "missing": coverage["missing_queues"],
        }
        if coverage["ok"]:
            status["worker_status"] = "ok"
        elif coverage["error"] == "no_workers":
            status["worker_status"] = "no workers"
        elif coverage["missing_queues"]:
            status["worker_status"] = "missing required queues"
        else:
            status["worker_status"] = "unknown"
    except Exception:
        status["worker_status"] = "unknown"

    return jsonify(status), 200


@main_bp.route("/readyz")
def readyz():
    """
    Readiness endpoint: app is ready to provide advertised functionality.

    Requires DB, Redis, ffmpeg, and worker coverage for all required queues.
    Returns 200 JSON on success, 503 JSON on failure.
    """
    from flask import jsonify
    import subprocess

    status = {
        "ready": True,
        "db": "ok",
        "redis": "ok",
        "ffmpeg": "ok",
        "worker": "ok",
        "queues": {},
    }

    try:
        db.session.execute(db.text("SELECT 1"))
    except Exception:
        status["ready"] = False
        status["db"] = "error"

    try:
        from redis import Redis
        broker_url = current_app.config.get("CELERY_BROKER_URL", "redis://localhost:6379/0")
        r = Redis.from_url(broker_url, socket_connect_timeout=1, socket_timeout=1)
        r.ping()
    except Exception:
        status["ready"] = False
        status["redis"] = "error"

    try:
        subprocess.run(["ffmpeg", "-version"], capture_output=True, check=True, timeout=2)
    except Exception:
        status["ready"] = False
        status["ffmpeg"] = "error"

    try:
        from extensions import celery as celery_app
        required = _required_celery_queues(celery_app)
        coverage = _inspect_celery_queue_coverage(celery_app, required, timeout=1.0)
        status["queues"] = {
            "required": coverage["required_queues"],
            "subscribed": coverage["subscribed_queues"],
            "missing": coverage["missing_queues"],
        }
        if not coverage["ok"]:
            status["ready"] = False
            status["worker"] = "error"
            if coverage["error"] == "no_workers":
                status["worker_reason"] = "no workers"
            elif coverage["error"] == "inspection_failed":
                status["worker_reason"] = "inspection failed"
            else:
                status["worker_reason"] = "missing required queues"
    except Exception:
        status["ready"] = False
        status["worker"] = "error"
        status["worker_reason"] = "inspection failed"

    code = 200 if status["ready"] else 503
    return jsonify(status), code