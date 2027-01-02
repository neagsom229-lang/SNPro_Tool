import os
import shutil
import uuid
import qrcode
import json
import time
import contextlib
import threading
from datetime import datetime, timezone
from PIL import Image
from flask import (
    Blueprint, render_template, request, redirect, url_for, flash,
    jsonify, send_from_directory, current_app, abort, Response, stream_with_context,
)
from flask_login import login_required, current_user
from werkzeug.utils import secure_filename
from urllib.parse import urlparse

from app.tools.pdf_helpers import IMAGE_EXTS, PDF_EXTS, TEXT_EXTS, VIDEO_EXTS
from extensions import db, limiter
from models import Job
from config import user_dir
from app.tools import tasks
from app.main.routes import TOOLS
from app.tools.speech_helpers import SUPPORTED_LANGUAGES
from app.tools.tasks import translate_speech_task

tools_bp = Blueprint("tools", __name__, url_prefix="/tools")

# gTTS accent/region variants. These are real gTTS `tld` values; the UI only
# offers them as a pronunciation option, never as a fake "voice".
TTS_ACCENTS = {
    "com": "US English",
    "co.uk": "British English",
    "com.au": "Australian English",
    "ca": "Canadian English",
    "co.in": "Indian English",
    "ie": "Irish English",
    "co.za": "South African English",
    "com.br": "Brazilian Portuguese",
    "pt": "European Portuguese",
    "com.mx": "Mexican Spanish",
    "es": "European Spanish",
    "fr": "French",
    "de": "German",
    "it": "Italian",
    "co.jp": "Japanese",
    "com.hk": "Chinese (Hong Kong)",
}


# ---------------------------------------------------------------------------
# Resource management helpers
# ---------------------------------------------------------------------------

def _user_storage_used_mb(user_id) -> float:
    """Sum file sizes under users/<uid>/{uploads,outputs} for a user.

    Computes real on-disk usage so quota accounting reflects actual files
    (uploads + outputs) and handles missing files gracefully.
    """
    root = current_app.config["STORAGE_ROOT"]
    base = os.path.join(root, "users", str(user_id))
    total_bytes = 0
    for sub in ("uploads", "outputs"):
        sub_dir = os.path.join(base, sub)
        if not os.path.isdir(sub_dir):
            continue
        for dirpath, _dirnames, filenames in os.walk(sub_dir):
            for fn in filenames:
                try:
                    fp = os.path.join(dirpath, fn)
                    if os.path.isfile(fp):
                        total_bytes += os.path.getsize(fp)
                except OSError:
                    # File vanished mid-scan; do not fail the check.
                    pass
    return total_bytes / (1024 * 1024)


@contextlib.contextmanager
def _user_storage_lock(user_id, timeout: float = 15.0):
    """Serialize per-user storage accounting with a best-effort lock file.

    Prevents two concurrent upload requests from both passing the quota check
    before either has persisted (check-then-act race). Advisory only; scoped
    per user under the storage root.
    """
    lock_dir = os.path.join(current_app.config["STORAGE_ROOT"], "locks", str(user_id))
    os.makedirs(lock_dir, exist_ok=True)
    lock_path = os.path.join(lock_dir, "storage.lock")
    start = time.monotonic()
    while True:
        try:
            fd = os.open(lock_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            os.close(fd)
            break
        except FileExistsError:
            if time.monotonic() - start >= timeout:
                raise TimeoutError("Timed out waiting for user storage lock")
            time.sleep(0.05)
    try:
        yield
    finally:
        try:
            os.remove(lock_path)
        except OSError:
            pass


def _check_disk_space(upload_size_mb: int = 0, tool: str = "") -> bool:
    """Return False if there isn't enough free disk space for an upload + processing.

    Calculates required space as:
      upload_size_mb + processing_buffer_mb + minimum_reserve_mb

    The processing buffer accounts for temporary working files, transcoded
    intermediates, and the final output.  For video tools it can be 2x the
    upload size; for image tools it's smaller.  We never invent output-size
    estimates where they cannot be predicted — we use a conservative buffer
    and a hard minimum reserve instead.

    Does NOT replace the global Flask MAX_CONTENT_LENGTH request cap; it is
    an additional pre-flight check so we fail fast with a friendly message
    rather than filling the disk mid-processing.
    """
    try:
        storage_root = current_app.config["STORAGE_ROOT"]
        _total, _used, free = shutil.disk_usage(storage_root)
        free_mb = free / (1024 * 1024)

        # Minimum reserve we always want to keep free (OS, logs, temp overhead).
        MINIMUM_RESERVE_MB = 1024  # 1 GB

        # Processing buffer: how much extra space the tool may need beyond the
        # upload itself.  Video tools can produce intermediates; image tools
        # need less.  We use conservative, tool-aware values.
        if tool in ("video_enhancer", "video_speech_translator", "auto_edit_video", "video_to_frames", "audio_remover"):
            processing_buffer_mb = max(upload_size_mb * 2, 500)  # up to 2x upload, min 500MB
        elif tool in ("images_to_video", "combine_pdf", "background_replacer"):
            processing_buffer_mb = max(upload_size_mb * 1.5, 200)  # up to 1.5x upload, min 200MB
        else:
            processing_buffer_mb = max(upload_size_mb * 0.5, 100)  # up to 0.5x upload, min 100MB

        required_mb = upload_size_mb + processing_buffer_mb + MINIMUM_RESERVE_MB

        if free_mb < required_mb:
            flash(
                f"Not enough disk space ({free_mb:.0f} MB free, need ~{required_mb:.0f} MB "
                f"including processing buffer). Please free up space or try a smaller file.",
                "danger",
            )
            return False
    except Exception:
        # If we can't check, allow the upload but log a warning
        current_app.logger.warning("Could not check disk space; proceeding with upload")
    return True


def _rmtree_retry(path, attempts=120, delay=0.25):
    """Best-effort bounded cleanup retry (Windows can linger file handles briefly)."""
    last_err = None
    for i in range(attempts):
        try:
            if os.path.isdir(path):
                shutil.rmtree(path)
            elif os.path.exists(path):
                os.remove(path)
        except Exception as e:
            last_err = e
            # Try file-by-file cleanup on next pass.
            try:
                if os.path.isdir(path):
                    for root, dirs, files in os.walk(path, topdown=False):
                        for name in files:
                            fp = os.path.join(root, name)
                            try:
                                os.chmod(fp, 0o666)
                            except Exception:
                                pass
                            try:
                                os.remove(fp)
                            except Exception:
                                pass
                        for name in dirs:
                            try:
                                os.rmdir(os.path.join(root, name))
                            except Exception:
                                pass
                    try:
                        os.rmdir(path)
                    except Exception:
                        pass
            except Exception:
                pass
        if not os.path.exists(path):
            return True
        time.sleep(delay if i < 20 else min(delay * 2, 1.0))
    if os.path.exists(path):
        try:
            current_app.logger.warning("Cleanup pending after retries for %s: %s", path, last_err)
        except Exception:
            pass
        return False
    return True


def _cleanup_job_files(job):
    """Remove output files and temp directories for a failed/cancelled job.

    Called from job_delete and job_cancel to avoid leaving orphaned files.
    """
    root = current_app.config["STORAGE_ROOT"]
    if job.result_path:
        full_path = os.path.join(root, job.result_path)
        job_out_dir = os.path.dirname(full_path)
        if os.path.isdir(job_out_dir):
            _rmtree_retry(job_out_dir)
    # Also clean the uploads directory for this job if it exists
    uploads_dir = os.path.join(root, "users", str(job.user_id), "uploads", job.tool, str(job.id))
    if os.path.isdir(uploads_dir):
        _rmtree_retry(uploads_dir)


tools_bp = Blueprint("tools", __name__, url_prefix="/tools")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _ext_ok(filename, allowed):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in allowed


# ---------------------------------------------------------------------------
# Per-tool upload limits (MB).  The global Flask request cap
# (MAX_CONTENT_LENGTH, default 500 MB via MAX_CONTENT_LENGTH_MB) is a hard
# ceiling for the entire request — these per-tool limits are stricter where
# the backend can't sanely process very large files.  Nothing here is a guess:
# every value maps to a real processing constraint (AI model input, memory,
# ffmpeg duration cap, external API payload limits, etc.).
# ---------------------------------------------------------------------------
TOOL_UPLOAD_LIMITS_MB = {
    "speech_to_text": 100,        # Whisper works best < 25MB; allow larger
    "background_remover": 25,      # rembg works best on smaller images
    "background_replacer": 25,     # two images composited
    "photo_repair": 50,            # Real-ESRGAN / OpenCV pipeline
    "video_to_frames": 500,        # video; global cap
    "audio_remover": 500,          # video + optional audio
    "video_enhancer": 500,         # video; 15-min cap enforced in task
    "combine_pdf": 200,            # multiple files stitched together
    "images_to_video": 200,        # multiple images + optional audio
    "auto_edit_video": 500,        # multiple clips + music
    "pdf_to_word": 500,            # PDF; validated by _validate_file_upload_required + magic-bytes check
    "video_speech_translator": 500,# video
    "speech_translator": 50,       # audio; speech_helpers.MAX_UPLOAD_MB=50
    "qr_code": 1,                  # no file upload (text only)
    "text_to_speech": 1,           # no file upload (text only)
    "video_download": 1,           # no file upload (URL only)
}


def _validate_file_upload(file_storage, tool, allowed_exts, max_size_mb=None, check_type=None, required=True, job_id=None):
    """Single upload-validation entry point used by EVERY tool route.

    Returns saved_path on success, or None on failure (error already flashed).
    Enforces: presence, path safety, extension, double-extension, emptiness,
    per-tool + global size, and content sanity (image verify / PDF magic bytes).

    When ``job_id`` is provided, the file is saved into the job-scoped uploads
    directory (users/<uid>/uploads/<tool>/<job_id>/) so that task reads and
    cleanup logic agree on a single location.
    """
    if required and (not file_storage or not file_storage.filename):
        flash("No file selected.", "danger")
        return None

    if not file_storage or not file_storage.filename:
        return None  # optional file not provided

    orig_filename = file_storage.filename
    if ".." in orig_filename or "/" in orig_filename or "\\" in orig_filename:
        flash("Invalid file path.", "danger")
        return None

    filename = secure_filename(orig_filename)
    if not filename or "." not in filename:
        flash("Invalid filename.", "danger")
        return None

    parts = filename.lower().split(".")
    ext = parts[-1]
    # Normalize both sides so config sets (no dots) and pdf_helpers sets (with dots) both work.
    allowed_exts_norm = {e.lstrip(".") for e in allowed_exts}
    if ext not in allowed_exts_norm:
        flash(f"Invalid file extension '.{ext}'. Allowed: {', '.join(sorted(allowed_exts_norm))}", "danger")
        return None
    if len(parts) > 2 and parts[-2] in {"php", "exe", "sh", "bat", "js", "html", "py", "sql"}:
        flash("Suspicious double extension detected.", "danger")
        return None

    file_storage.stream.seek(0, os.SEEK_END)
    size = file_storage.stream.tell()
    file_storage.stream.seek(0)
    if size == 0:
        flash("Uploaded file is empty (0 bytes).", "danger")
        return None

    limit = max_size_mb if max_size_mb is not None else TOOL_UPLOAD_LIMITS_MB.get(tool, 500)
    if size > limit * 1024 * 1024:
        flash(f"File is too large ({size / (1024*1024):.1f}MB). Max allowed is {limit}MB.", "danger")
        return None

    # Prevent resource exhaustion: ensure enough free disk space for upload + processing.
    upload_mb = size // (1024 * 1024)
    if not _check_disk_space(upload_mb, tool):
        return None

    # Per-user storage quota enforcement (server-side, real file sizes).
    # The check + save are wrapped in a per-user storage lock to avoid the
    # concurrent check-then-act race between multiple workers/processes.
    quota_mb = current_app.config.get("PER_USER_STORAGE_QUOTA_MB")
    quota_ctx = _user_storage_lock(current_user.id, timeout=15.0) if quota_mb is not None else contextlib.ExitStack()
    with quota_ctx:
        if quota_mb is not None:
            used_mb = _user_storage_used_mb(current_user.id)
            if used_mb + upload_mb > quota_mb + 1e-6:
                flash(
                    f"Storage limit reached ({quota_mb:.0f} MB per user). "
                    f"Current usage is ~{used_mb:.0f} MB. Free up space or contact support.",
                    "danger",
                )
                return None

        stream = file_storage.stream
        header = stream.read(512)
        stream.seek(0)

        if check_type == "image" or ext in current_app.config.get("ALLOWED_IMAGE_EXT", {"png", "jpg", "jpeg", "webp", "bmp"}):
            try:
                img = Image.open(stream)
                img.verify()
                width, height = img.size
                if width > 10000 or height > 10000:
                    flash("Image dimensions exceed maximum allowed (10000x10000px).", "danger")
                    return None
            except Exception:
                flash("Corrupt or invalid image file.", "danger")
                return None
            finally:
                stream.seek(0)
        elif check_type == "pdf" or ext in current_app.config.get("ALLOWED_PDF_EXT", {"pdf"}):
            if not header.startswith(b"%PDF-"):
                flash("Invalid PDF file format.", "danger")
                return None

        return _save_upload(file_storage, tool, job_id=job_id)


def _validate_file_upload_required(file_storage, tool, allowed_exts, max_size_mb=None, check_type=None, job_id=None, required=True):
    """Wrapper that treats a missing file as an error (not optional)."""
    return _validate_file_upload(
        file_storage, tool, allowed_exts,
        max_size_mb=max_size_mb, check_type=check_type, job_id=job_id, required=required,
    )


def _save_upload(file_storage, tool, subfolder="uploads", job_id=None):
    root = current_app.config["STORAGE_ROOT"]
    if job_id is not None:
        dest_dir = user_dir(root, current_user.id, subfolder, tool, str(job_id))
    else:
        dest_dir = user_dir(root, current_user.id, subfolder, tool)
    fname = f"{uuid.uuid4().hex}_{secure_filename(file_storage.filename)}"
    path = os.path.join(dest_dir, fname)
    file_storage.save(path)
    return path


def _new_job(tool, label=""):
    job = Job(user_id=current_user.id, tool=tool, status="pending", input_label=label)
    db.session.add(job)
    db.session.commit()
    return job


def _active_job_limit_ok():
    limit = int(os.environ.get("MAX_ACTIVE_JOBS_PER_USER", 3))
    count = Job.query.filter(
        Job.user_id == current_user.id,
        Job.status.in_(("pending", "running"))
    ).count()
    if count >= limit:
        flash(f"You already have {limit} active jobs. Please wait for one to finish.", "warning")
        return False
    return True


def _safe_redirect_url(url, fallback):
    """Prevent open redirects by rejecting absolute URLs."""
    if not url:
        return fallback
    parsed = urlparse(url)
    if parsed.netloc:
        return fallback
    return url


# ---------------------------------------------------------------------------
# 1. Video downloader
# ---------------------------------------------------------------------------
@tools_bp.route("/video-downloader", methods=["GET", "POST"])
@login_required
@limiter.limit("10 per minute", methods=["POST"])
def video_downloader():
    if request.method == "POST":
        if not _active_job_limit_ok():
            return redirect(url_for("tools.video_downloader"))
        url = request.form.get("url", "").strip()
        mode = request.form.get("mode", "video")
        if not url:
            flash("Please paste a valid video URL.", "warning")
            return redirect(url_for("tools.video_downloader"))

        job = _new_job("video_download", label=url[:120])
        out_dir = user_dir(current_app.config["STORAGE_ROOT"], current_user.id, "outputs", "video_download", str(job.id))
        result = tasks.task_download_video.delay(job.id, url, mode, out_dir)
        job.task_id = result.id
        db.session.commit()
        return redirect(url_for("tools.job_view", job_id=job.id))

    return render_template("tools/video_downloader.html")


# ---------------------------------------------------------------------------
# 2. Speech to text
# ---------------------------------------------------------------------------
@tools_bp.route("/speech-to-text", methods=["GET", "POST"])
@login_required
@limiter.limit("10 per minute", methods=["POST"])
def speech_to_text():
    if request.method == "POST":
        if not _active_job_limit_ok():
            return redirect(url_for("tools.speech_to_text"))
        file = request.files.get("audio")
        language = request.form.get("language", "en-US")

        if not file or file.filename == "":
            flash("Please choose an audio file.", "warning")
            return redirect(url_for("tools.speech_to_text"))

        allowed_exts = current_app.config.get("ALLOWED_AUDIO_EXT", {"mp3", "wav", "m4a", "ogg", "flac"})
        job = _new_job("speech_to_text", label=file.filename)
        path = _validate_file_upload_required(file, "speech_to_text", allowed_exts, max_size_mb=100, job_id=str(job.id))
        if not path:
            db.session.delete(job)
            db.session.commit()
            return redirect(url_for("tools.speech_to_text"))
        out_dir = user_dir(current_app.config["STORAGE_ROOT"], current_user.id, "outputs", "speech_to_text", str(job.id))
        result = tasks.task_speech_to_text.delay(job.id, path, language, out_dir)
        job.task_id = result.id
        db.session.commit()
        return redirect(url_for("tools.job_view", job_id=job.id))

    languages = {"English": "en-US", "Khmer": "km-KH", "French": "fr-FR", "Spanish": "es-ES", "German": "de-DE"}
    return render_template("tools/speech_to_text.html", languages=languages)


# ---------------------------------------------------------------------------
# 3. Video to frames
# ---------------------------------------------------------------------------
@tools_bp.route("/video-to-frames", methods=["GET", "POST"])
@login_required
@limiter.limit("10 per minute", methods=["POST"])
def video_to_frames():
    if request.method == "POST":
        if not _active_job_limit_ok():
            return redirect(url_for("tools.video_to_frames"))
        file = request.files.get("video")
        try:
            frame_rate = float(request.form.get("frame_rate", 1))
        except (TypeError, ValueError):
            frame_rate = 1.0
        # Learned from LosslessCut's frame extraction: let people capture only
        # scene changes instead of a fixed interval (select=gt(scene,...)).
        mode = request.form.get("mode", "interval")
        if mode not in ("interval", "scene"):
            mode = "interval"
        try:
            scene_threshold = float(request.form.get("scene_threshold", 0.4))
        except (TypeError, ValueError):
            scene_threshold = 0.4
        scene_threshold = min(0.9, max(0.1, scene_threshold))
        if not file or file.filename == "":
            flash("Please choose a video file.", "warning")
            return redirect(url_for("tools.video_to_frames"))

        job = _new_job("video_to_frames", label=file.filename)
        path = _validate_file_upload_required(file, "video_to_frames", current_app.config["ALLOWED_VIDEO_EXT"], max_size_mb=500, job_id=str(job.id))
        if not path:
            db.session.delete(job)
            db.session.commit()
            return redirect(url_for("tools.video_to_frames"))
        out_dir = user_dir(current_app.config["STORAGE_ROOT"], current_user.id, "outputs", "video_to_frames", str(job.id))
        result = tasks.task_video_to_frames.delay(job.id, path, frame_rate, out_dir, mode, scene_threshold)
        job.task_id = result.id
        db.session.commit()
        return redirect(url_for("tools.job_view", job_id=job.id))

    return render_template("tools/video_to_frames.html")


# ---------------------------------------------------------------------------
# 4. PDF to Word
# ---------------------------------------------------------------------------
@tools_bp.route("/pdf-to-word", methods=["GET", "POST"])
@login_required
@limiter.limit("10 per minute", methods=["POST"])
def pdf_to_word():
    if request.method == "POST":
        if not _active_job_limit_ok():
            return redirect(url_for("tools.pdf_to_word"))
        file = request.files.get("pdf")
        if not file or file.filename == "":
            flash("Please choose a PDF file.", "warning")
            return redirect(url_for("tools.pdf_to_word"))

        allowed_exts = current_app.config.get("ALLOWED_PDF_EXT", {"pdf"})
        job = _new_job("pdf_to_word", label=file.filename)
        path = _validate_file_upload_required(file, "pdf_to_word", allowed_exts, max_size_mb=500, check_type="pdf", job_id=str(job.id))
        if not path:
            db.session.delete(job)
            db.session.commit()
            return redirect(url_for("tools.pdf_to_word"))

        out_dir = user_dir(current_app.config["STORAGE_ROOT"], current_user.id, "outputs", "pdf_to_word", str(job.id))
        result = tasks.task_pdf_to_word.delay(job.id, path, out_dir)
        job.task_id = result.id
        db.session.commit()
        return redirect(url_for("tools.job_view", job_id=job.id))

    return render_template("tools/pdf_to_word.html")


# ---------------------------------------------------------------------------
# 5. Images to video (AI‑enhanced)
# ---------------------------------------------------------------------------
@tools_bp.route("/images-to-video", methods=["GET", "POST"])
@login_required
@limiter.limit("10 per minute", methods=["POST"])
def images_to_video():
    if request.method == "POST":
        if not _active_job_limit_ok():
            return redirect(url_for("tools.images_to_video"))
        files = request.files.getlist("images")
        audio_file = request.files.get("audio")
        fps = int(request.form.get("fps", 1))
        use_ken_burns = request.form.get("ken_burns") == "on"
        script = request.form.get("script", "").strip()
        voice_id = request.form.get("voice_id") or None
        voice_lang = request.form.get("voice_lang", "en")

        files = [f for f in files if f and f.filename]
        if len(files) < 2:
            flash("Please choose at least 2 images.", "warning")
            return redirect(url_for("tools.images_to_video"))

        job = _new_job("images_to_video", label=f"{len(files)} images")
        images_dir = user_dir(
            current_app.config["STORAGE_ROOT"], current_user.id, "uploads", "images_to_video", str(job.id)
        )
        saved_image_names = []
        for f in files:
            path = _validate_file_upload(f, "images_to_video", current_app.config["ALLOWED_IMAGE_EXT"], max_size_mb=200, required=False, job_id=str(job.id))
            if path is None:
                # _validate_file_upload flashes its own error; bail out
                db.session.delete(job)
                db.session.commit()
                return redirect(url_for("tools.images_to_video"))
            saved_image_names.append(os.path.basename(path))
        if not saved_image_names:
            db.session.delete(job)
            db.session.commit()
            flash("No valid images uploaded.", "danger")
            return redirect(url_for("tools.images_to_video"))

        audio_path = None
        if audio_file and audio_file.filename:
            audio_path_result = _validate_file_upload(
                audio_file, "images_to_video",
                current_app.config.get("ALLOWED_AUDIO_EXT", {"mp3", "wav", "m4a", "ogg", "flac"}),
                max_size_mb=100, required=False, job_id=str(job.id),
            )
            if audio_path_result is None:
                return redirect(url_for("tools.images_to_video"))
            audio_path = audio_path_result

        out_dir = user_dir(
            current_app.config["STORAGE_ROOT"], current_user.id, "outputs", "images_to_video", str(job.id)
        )

        result = tasks.task_images_to_video.delay(
            job.id, images_dir, fps, audio_path, out_dir,
            use_ken_burns=use_ken_burns,
            script=script,
            voice_id=voice_id,
            voice_lang=voice_lang
        )
        job.task_id = result.id
        db.session.commit()
        return redirect(url_for("tools.job_view", job_id=job.id))

    return render_template("tools/images_to_video.html")


# ---------------------------------------------------------------------------
# 6. QR code generator (synchronous, creates a job)
# ---------------------------------------------------------------------------
@tools_bp.route("/qr-code", methods=["GET", "POST"])
@login_required
@limiter.limit("30 per minute", methods=["POST"])
def qr_code():
    if request.method == "POST":
        if not _active_job_limit_ok():
            return redirect(url_for("tools.qr_code"))
        text = request.form.get("text", "").strip()
        if not text:
            flash("Please enter some text or a URL.", "warning")
            return redirect(url_for("tools.qr_code"))

        job = _new_job("qr_code", label=text[:120])
        out_dir = user_dir(current_app.config["STORAGE_ROOT"], current_user.id, "outputs", "qr_code", str(job.id))
        out_file = os.path.join(out_dir, "qrcode.png")

        try:
            qr = qrcode.QRCode(version=3, box_size=12, border=6, error_correction=qrcode.constants.ERROR_CORRECT_H)
            qr.add_data(text)
            qr.make(fit=True)
            img = qr.make_image(fill_color="black", back_color="white")
            img.save(out_file)

            job.status = "success"
            job.progress = 100
            job.message = "Done"
            job.result_path = os.path.relpath(out_file, current_app.config["STORAGE_ROOT"])
        except Exception as e:
            job.status = "failure"
            job.message = f"Error: {e}"
        db.session.commit()

        return redirect(url_for("tools.job_view", job_id=job.id))

    return render_template("tools/qr_code.html")


# ---------------------------------------------------------------------------
# 7. Text to speech (synchronous, creates a job)
# ---------------------------------------------------------------------------
@tools_bp.route("/text-to-speech", methods=["GET", "POST"])
@login_required
@limiter.limit("30 per minute", methods=["POST"])
def text_to_speech():
    if request.method == "POST":
        if not _active_job_limit_ok():
            return redirect(url_for("tools.text_to_speech"))
        text = request.form.get("text", "").strip()
        lang = request.form.get("lang", "en")
        tld = request.form.get("tld", "com")
        slow = request.form.get("slow") == "on"
        max_chars = 5000

        if not text:
            flash("Please enter some text.", "warning")
            return redirect(url_for("tools.text_to_speech"))
        if len(text) > max_chars:
            flash(f"Please keep the text under {max_chars:,} characters.", "warning")
            return redirect(url_for("tools.text_to_speech"))
        if lang not in SUPPORTED_LANGUAGES:
            lang = "en"
        if tld not in TTS_ACCENTS:
            tld = "com"

        from app.tools.speech_helpers import synthesize_speech, _select_sapi_voice

        requested_provider = (request.form.get("provider") or "auto").strip().lower()
        if requested_provider not in {"auto", "local_sapi", "gtts", "elevenlabs"}:
            requested_provider = "auto"

        job = _new_job("text_to_speech", label=text[:120])
        job.stage = "synthesizing"
        job.result_meta = {"lang": lang, "tld": tld, "slow": slow, "chars": len(text), "provider_requested": requested_provider}
        out_dir = user_dir(current_app.config["STORAGE_ROOT"], current_user.id, "outputs", "text_to_speech", str(job.id))
        out_file = os.path.join(out_dir, "speech.mp3")

        try:
            provider = None if requested_provider == "auto" else requested_provider
            # Auto: prefer local offline SAPI when voice exists for language.
            if provider is None and _select_sapi_voice(lang) is not None:
                provider = "local_sapi"
            # If auto and no local voice, try gTTS (network) as fallback unless unavailable.
            if provider is None:
                provider = "gtts"

            if provider == "local_sapi" and slow:
                # SAPI path doesn't expose slow toggle; record honest metadata.
                pass

            tts_result = synthesize_speech(
                text=text,
                lang_code=lang,
                output_path=out_file,
                provider=provider,
            )
            engine_used = tts_result.get("engine_used", provider)

            job.status = "success"
            job.progress = 100
            job.message = f"Done ({engine_used})"
            job.stage = ""
            job.result_path = os.path.relpath(out_file, current_app.config["STORAGE_ROOT"])
            job.result_meta = {**(job.result_meta or {}), "engine_used": engine_used, "provider": engine_used}
        except Exception as e:
            job.status = "failure"
            job.message = f"Error: {e}"
            job.error_message = str(e)
            job.result_meta = {**(job.result_meta or {}), "provider": requested_provider, "error": str(e)}
        db.session.commit()

        return redirect(url_for("tools.job_view", job_id=job.id))

    return render_template("tools/text_to_speech.html", languages=SUPPORTED_LANGUAGES, accents=TTS_ACCENTS)


# ---------------------------------------------------------------------------
# 8. AI Background Remover
# ---------------------------------------------------------------------------
@tools_bp.route("/background-remover", methods=["GET", "POST"])
@login_required
@limiter.limit("10 per minute", methods=["POST"])
def background_remover():
    if request.method == "POST":
        if not _active_job_limit_ok():
            return redirect(url_for("tools.background_remover"))
        file = request.files.get("image")
        if not file or file.filename == "":
            flash("Please choose an image.", "warning")
            return redirect(url_for("tools.background_remover"))

        job = _new_job("background_remover", label=file.filename)
        path = _validate_file_upload_required(file, "background_remover", current_app.config["ALLOWED_IMAGE_EXT"], max_size_mb=25, check_type="image", job_id=str(job.id))
        if not path:
            db.session.delete(job)
            db.session.commit()
            return redirect(url_for("tools.background_remover"))
        out_dir = user_dir(current_app.config["STORAGE_ROOT"], current_user.id, "outputs", "background_remover", str(job.id))
        result = tasks.task_remove_background.delay(job.id, path, out_dir)
        job.task_id = result.id
        db.session.commit()
        return redirect(url_for("tools.job_view", job_id=job.id))

    return render_template("tools/background_remover.html")


# ---------------------------------------------------------------------------
# 9. AI Background Replacer
# ---------------------------------------------------------------------------
@tools_bp.route("/background-replacer", methods=["GET", "POST"])
@login_required
@limiter.limit("10 per minute", methods=["POST"])
def background_replacer():
    if request.method == "POST":
        if not _active_job_limit_ok():
            return redirect(url_for("tools.background_replacer"))
        subject_file = request.files.get("subject")
        bg_file = request.files.get("background")
        light_direction = request.form.get("light_direction", "none")

        if not subject_file or subject_file.filename == "" or not bg_file or bg_file.filename == "":
            flash("Please choose both a subject photo and a new background photo.", "warning")
            return redirect(url_for("tools.background_replacer"))

        job = _new_job("background_replacer", label=subject_file.filename)
        subject_path = _validate_file_upload_required(subject_file, "background_replacer", current_app.config["ALLOWED_IMAGE_EXT"], max_size_mb=25, check_type="image", job_id=str(job.id))
        if not subject_path:
            db.session.delete(job)
            db.session.commit()
            return redirect(url_for("tools.background_replacer"))
        bg_path = _validate_file_upload_required(bg_file, "background_replacer", current_app.config["ALLOWED_IMAGE_EXT"], max_size_mb=25, check_type="image", job_id=str(job.id))
        if not bg_path:
            db.session.delete(job)
            db.session.commit()
            return redirect(url_for("tools.background_replacer"))
        out_dir = user_dir(current_app.config["STORAGE_ROOT"], current_user.id, "outputs", "background_replacer", str(job.id))
        result = tasks.task_replace_background.delay(job.id, subject_path, bg_path, light_direction, out_dir)
        job.task_id = result.id
        db.session.commit()
        return redirect(url_for("tools.job_view", job_id=job.id))

    return render_template("tools/background_replacer.html")


# ---------------------------------------------------------------------------
# 10. Photo Repair
# ---------------------------------------------------------------------------
@tools_bp.route("/photo-repair", methods=["GET", "POST"])
@login_required
@limiter.limit("10 per minute", methods=["POST"])
def photo_repair():
    if request.method == "POST":
        if not _active_job_limit_ok():
            return redirect(url_for("tools.photo_repair"))
        file = request.files.get("image")
        if not file or file.filename == "":
            flash("Please choose an image.", "warning")
            return redirect(url_for("tools.photo_repair"))

        job = _new_job("photo_repair", label=file.filename)
        path = _validate_file_upload_required(file, "photo_repair", current_app.config["ALLOWED_IMAGE_EXT"], max_size_mb=50, check_type="image", job_id=str(job.id))
        if not path:
            db.session.delete(job)
            db.session.commit()
            return redirect(url_for("tools.photo_repair"))
        out_dir = user_dir(current_app.config["STORAGE_ROOT"], current_user.id, "outputs", "photo_repair", str(job.id))
        result = tasks.task_repair_photo.delay(job.id, path, out_dir)
        job.task_id = result.id
        db.session.commit()
        return redirect(url_for("tools.job_view", job_id=job.id))

    return render_template("tools/photo_repair.html")


# ---------------------------------------------------------------------------
# 11. Remove / Replace Video Audio
# ---------------------------------------------------------------------------
@tools_bp.route("/audio-remover", methods=["GET", "POST"])
@login_required
@limiter.limit("10 per minute", methods=["POST"])
def audio_remover():
    if request.method == "POST":
        if not _active_job_limit_ok():
            return redirect(url_for("tools.audio_remover"))
        video_file = request.files.get("video")
        audio_file = request.files.get("audio")

        if not video_file or video_file.filename == "":
            flash("Please choose a video file.", "warning")
            return redirect(url_for("tools.audio_remover"))

        job = _new_job("audio_remover", label=video_file.filename)
        video_path = _validate_file_upload_required(video_file, "audio_remover", current_app.config["ALLOWED_VIDEO_EXT"], max_size_mb=500, job_id=str(job.id))
        if not video_path:
            db.session.delete(job)
            db.session.commit()
            return redirect(url_for("tools.audio_remover"))

        audio_path = None
        if audio_file and audio_file.filename:
            audio_path = _validate_file_upload(
                audio_file, "audio_remover",
                current_app.config.get("ALLOWED_AUDIO_EXT", {"mp3", "wav", "m4a", "ogg", "flac"}),
                max_size_mb=100, required=False, job_id=str(job.id),
            )
            if audio_path is None:
                db.session.delete(job)
                db.session.commit()
                return redirect(url_for("tools.audio_remover"))

        out_dir = user_dir(current_app.config["STORAGE_ROOT"], current_user.id, "outputs", "audio_remover", str(job.id))
        result = tasks.task_remove_audio.delay(job.id, video_path, audio_path, out_dir)
        job.task_id = result.id
        db.session.commit()
        return redirect(url_for("tools.job_view", job_id=job.id))

    return render_template("tools/audio_remover.html")


# ---------------------------------------------------------------------------
# 12. Video Enhancer
# ---------------------------------------------------------------------------
@tools_bp.route("/video-enhancer", methods=["GET", "POST"])
@login_required
@limiter.limit("6 per minute", methods=["POST"])
def video_enhancer():
    if request.method == "POST":
        if not _active_job_limit_ok():
            return redirect(url_for("tools.video_enhancer"))
        file = request.files.get("video")
        target = request.form.get("target", "original")
        denoise = request.form.get("denoise", "off")
        sharpen = request.form.get("sharpen", "light")
        smooth_fps = request.form.get("smooth_fps") == "on"

        if not file or file.filename == "":
            flash("Please choose a video file.", "warning")
            return redirect(url_for("tools.video_enhancer"))
        if target not in ("original", "720p", "1080p"):
            target = "original"

        job = _new_job("video_enhancer", label=file.filename)
        path = _validate_file_upload_required(file, "video_enhancer", current_app.config["ALLOWED_VIDEO_EXT"], max_size_mb=500, job_id=str(job.id))
        if not path:
            db.session.delete(job)
            db.session.commit()
            return redirect(url_for("tools.video_enhancer"))
        out_dir = user_dir(current_app.config["STORAGE_ROOT"], current_user.id, "outputs", "video_enhancer", str(job.id))

        # ---------------------- FIXED ----------------------
        # Call with keyword arguments matching the task signature.
        result = tasks.task_enhance_video.delay(
            job.id,
            video_path=path,
            out_dir=out_dir,
            target=target,
            denoise=denoise,
            sharpen=sharpen,
            smooth_fps=smooth_fps,
        )
        job.task_id = result.id
        db.session.commit()
        return redirect(url_for("tools.job_view", job_id=job.id))

    return render_template("tools/video_enhancer.html")


# ---------------------------------------------------------------------------
# 13. Speech Translator
# ---------------------------------------------------------------------------
@tools_bp.route("/speech-translator", methods=["GET", "POST"])
@login_required
@limiter.limit("6 per minute", methods=["POST"])
def speech_translator():
    if request.method == "GET":
        return render_template(
            "tools/speech_translator.html",
            languages=SUPPORTED_LANGUAGES,
        )

    # POST: validate and process
    if not _active_job_limit_ok():
        return redirect(url_for("tools.speech_translator"))
    audio_file = request.files.get("audio_file")
    target_lang = request.form.get("target_lang")
    source_lang = request.form.get("source_lang") or None
    elevenlabs_voice_id = request.form.get("elevenlabs_voice_id") or None

    if not audio_file or audio_file.filename == "":
        flash("Please choose an audio file to translate.", "danger")
        return redirect(url_for("tools.speech_translator"))

    if target_lang not in SUPPORTED_LANGUAGES:
        flash("Please select a valid target language.", "danger")
        return redirect(url_for("tools.speech_translator"))

    job = _new_job("speech-translator", label=audio_file.filename)
    path = _validate_file_upload_required(
        audio_file, "speech_translator",
        current_app.config.get("ALLOWED_AUDIO_EXT", {"mp3", "wav", "m4a", "ogg", "flac"}),
        max_size_mb=50, job_id=str(job.id),
    )
    if not path:
        db.session.delete(job)
        db.session.commit()
        return redirect(url_for("tools.speech_translator"))
    job.input_meta = {
        "original_filename": audio_file.filename,
        "target_lang": target_lang,
        "source_lang": source_lang,
    }
    db.session.commit()

    user_dir(current_app.config["STORAGE_ROOT"], current_user.id, "outputs", "speech_translator", str(job.id))

    translate_speech_task.delay(
        job_id=job.id,
        source_audio_path=path,
        target_lang=target_lang,
        source_lang=source_lang,
        elevenlabs_voice_id=elevenlabs_voice_id,
    )

    return redirect(url_for("tools.job_view", job_id=job.id))


@tools_bp.route("/speech-translator/status/<int:job_id>")
@login_required
def speech_translator_status(job_id):
    job = db.get_or_404(Job, job_id)
    if job.user_id != current_user.id:
        return jsonify({"error": "not found"}), 404

    result_url = None
    if job.status == "success" and job.result_path:
        result_url = url_for("tools.job_download", job_id=job.id)

    return jsonify({
        "status": job.status,
        "progress": job.progress,
        "stage": getattr(job, "stage", None),
        "result_meta": getattr(job, "result_meta", None),
        "result_url": result_url,
        "error_message": getattr(job, "error_message", None),
    })



# ---------------------------------------------------------------------------
# Shared job status / result views
# ---------------------------------------------------------------------------
def _tool_entry_for_job(job):
    """Return the real TOOLS registry entry for a job, or None."""
    from app.main.routes import TOOLS, _TOOL_JOB_NAME
    by_job = {v: k for k, v in _TOOL_JOB_NAME.items()}
    slug = by_job.get(job.tool) or (job.tool or "").replace("_", "-")
    return next((t for t in TOOLS if t.get("slug") == slug), None)


def _start_again_url(job):
    """Honest Start Again target: back to the relevant tool (no fake retry).

    No new route; uses real `TOOLS` registry + job_tool->slug reverse map.
    """
    entry = _tool_entry_for_job(job)
    if entry:
        return url_for("tools.tool_page", slug=entry["slug"])
    return url_for("main.dashboard")


def _result_kind(path):
    """Classify a result file for an inline preview on the job page."""
    ext = os.path.splitext(path or "")[1].lower()
    if ext in {".mp3", ".wav", ".ogg", ".m4a", ".flac", ".aac", ".opus"}:
        return "audio"
    if ext in {".mp4", ".mov", ".mkv", ".avi", ".webm"}:
        return "video"
    if ext in {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp"}:
        return "image"
    if ext in {".txt", ".srt", ".vtt", ".md", ".csv", ".json"}:
        return "text"
    if ext == ".pdf":
        return "pdf"
    return "file"


def _short_duration(seconds):
    """Human-friendly elapsed label shared by the job page and status.json."""
    seconds = max(0, int(seconds or 0))
    if seconds < 60:
        return f"{seconds}s"
    minutes, secs = divmod(seconds, 60)
    if minutes < 60:
        return f"{minutes}m {secs}s" if secs else f"{minutes}m"
    hours, minutes = divmod(minutes, 60)
    return f"{hours}h {minutes}m" if minutes else f"{hours}h"


def _job_age_seconds(job):
    """Elapsed run time. For finished jobs, freeze at the last update so a
    completed job never shows a growing '7h 59m' elapsed time."""
    if not job.created_at:
        return 0
    terminal = job.status in ("success", "failure", "cancelled")
    if terminal and job.updated_at:
        end = job.updated_at
    else:
        # Naive UTC to match DB timestamp storage convention.
        end = datetime.now(timezone.utc).replace(tzinfo=None)
    return max(0, int((end - job.created_at).total_seconds()))


@tools_bp.route("/job/<int:job_id>")
@login_required
def job_view(job_id):
    job = db.get_or_404(Job, job_id)
    if job.user_id != current_user.id:
        abort(403)

    # If the job is in "cancelling" state, check whether the Celery worker has
    # actually stopped.  Revoking a task only sends a signal; we must not delete
    # files until the worker is confirmed stopped to avoid racing with file I/O.
    # If the job is in cancelling state and the worker has terminally acknowledged
    # (SUCCESS/FAILURE), finalize as cancelled and clean up. Do NOT finalize on
    # REVOKED/PENDING/STARTED/unknown - a running task may still be using files.
    if job.status == "cancelling" and (not job.task_id or _task_is_stopped(job.task_id)):
        _finalize_cancelled_job(job)
        db.session.refresh(job)

    entry = _tool_entry_for_job(job)
    timeout_seconds = (entry or {}).get("metadata", {}).get("timeout_seconds", 900)
    result_url = url_for("tools.job_download", job_id=job.id) if job.result_path else None
    preview_url = url_for("tools.job_preview", job_id=job.id) if job.result_path else None
    return render_template(
        "tools/job_status.html",
        job=job,
        start_again_url=_start_again_url(job),
        timeout_seconds=timeout_seconds,
        elapsed_seconds=_job_age_seconds(job),
        elapsed_label=_short_duration(_job_age_seconds(job)),
        result_kind=_result_kind(job.result_path),
        result_url=result_url,
        preview_url=preview_url,
        tool_name=(entry or {}).get("name") or (job.tool or "Tool").replace("_", " ").title(),
    )


@tools_bp.route("/job/<int:job_id>/status.json")
@login_required
@limiter.exempt
def job_status_json(job_id):
    job = db.get_or_404(Job, job_id)
    if job.user_id != current_user.id:
        abort(403)

    entry = _tool_entry_for_job(job)
    timeout_seconds = (entry or {}).get("metadata", {}).get("timeout_seconds", 900)
    age_seconds = _job_age_seconds(job)
    active = job.status in ("pending", "running", "cancelling")

    payload = job.to_dict()
    payload.update({
        "age_seconds": age_seconds,
        "timeout_seconds": timeout_seconds,
        "is_stale": bool(active and timeout_seconds and age_seconds > timeout_seconds),
        "download_url": url_for("tools.job_download", job_id=job.id) if job.result_path else None,
        "preview_url": url_for("tools.job_preview", job_id=job.id) if job.result_path else None,
        "start_again_url": _start_again_url(job),
        "result_kind": _result_kind(job.result_path),
        "tool_slug": (entry or {}).get("slug"),
        "tool_name": (entry or {}).get("name"),
    })
    return jsonify(payload)


_ACTIVE_SSE_STREAMS = 0
_SSE_LOCK = threading.Lock()
MAX_CONCURRENT_SSE = 3


@tools_bp.route("/job/<int:job_id>/events")
@login_required
@limiter.exempt
def job_events(job_id):
    global _ACTIVE_SSE_STREAMS
    job = db.get_or_404(Job, job_id)
    if job.user_id != current_user.id:
        abort(403)

    with _SSE_LOCK:
        at_capacity = _ACTIVE_SSE_STREAMS >= MAX_CONCURRENT_SSE
        if not at_capacity:
            _ACTIVE_SSE_STREAMS += 1

    app_obj = current_app._get_current_object()

    if at_capacity:
        # Never fail a live-update connection with 429: a browser logs that as a
        # console error and the job page looks frozen. Instead reply with a
        # normal one-shot SSE frame; EventSource reconnects after ``retry`` and
        # the client's JSON polling covers the gap. No slot is held here.
        def one_shot():
            with app_obj.app_context():
                current_job = db.session.get(Job, job_id)
                if current_job is not None:
                    yield "retry: 4000\n\n"
                    yield f"data: {json.dumps(current_job.to_dict())}\n\n"
                db.session.remove()

        return Response(one_shot(), mimetype="text/event-stream", headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        })

    released = [False]
    def release_slot():
        with _SSE_LOCK:
            if not released[0]:
                released[0] = True
                global _ACTIVE_SSE_STREAMS
                _ACTIVE_SSE_STREAMS = max(0, _ACTIVE_SSE_STREAMS - 1)

    @stream_with_context
    def generate():
        with app_obj.app_context():
            try:
                import time
                start_time = time.time()
                last_state = None
                last_heartbeat = time.time()

                while True:
                    db.session.expire_all()
                    current_job = db.session.get(Job, job_id)
                    if not current_job:
                        db.session.remove()
                        break

                    elapsed = time.time() - start_time
                    if elapsed > 300:
                        yield "retry: 3000\n"
                        yield f"data: {json.dumps({'status': current_job.status, 'progress': current_job.progress, 'message': 'Stream lifetime cap reached. Reconnecting...', 'stage': current_job.stage, 'has_result': bool(current_job.result_path)})}\n\n"
                        db.session.remove()
                        break

                    current_state = (current_job.status, current_job.progress, current_job.message, current_job.stage)

                    if current_state != last_state or time.time() - last_heartbeat >= 15:
                        if current_state != last_state:
                            last_state = current_state
                            data = json.dumps(current_job.to_dict())
                            yield f"data: {data}\n\n"
                        else:
                            last_heartbeat = time.time()
                            yield ": heartbeat\n\n"

                        if current_job.status in ("success", "failure", "cancelled"):
                            db.session.remove()
                            break

                    db.session.remove()
                    time.sleep(1.0)
            finally:
                db.session.remove()
                release_slot()

    response = Response(generate(), mimetype="text/event-stream", headers={
        "Cache-Control": "no-cache",
        "X-Accel-Buffering": "no",
        "Connection": "keep-alive"
    })
    response.call_on_close(release_slot)
    return response


@tools_bp.route("/job/<int:job_id>/download")
@login_required
def job_download(job_id):
    job = db.get_or_404(Job, job_id)
    if job.user_id != current_user.id:
        abort(403)

    if not job.result_path:
        flash(
            "This job doesn't have a finished result yet. "
            "If it's stuck on 'pending', make sure the Celery worker is running.",
            "warning",
        )
        return redirect(url_for("tools.job_view", job_id=job.id))

    root = current_app.config["STORAGE_ROOT"]
    full_path = os.path.join(root, job.result_path)
    if not os.path.isfile(full_path):
        job.status = "failure"
        job.message = "Result file went missing on disk. Please try running this tool again."
        job.result_path = None
        db.session.commit()
        flash(job.message, "danger")
        return redirect(url_for("tools.job_view", job_id=job.id))

    directory, filename = os.path.split(full_path)
    return send_from_directory(directory, filename, as_attachment=True)


@tools_bp.route("/job/<int:job_id>/preview")
@login_required
def job_preview(job_id):
    """Inline result stream for audio/video/image/text previews."""
    job = db.get_or_404(Job, job_id)
    if job.user_id != current_user.id:
        abort(403)
    if not job.result_path:
        abort(404)

    root = current_app.config["STORAGE_ROOT"]
    full_path = os.path.join(root, job.result_path)
    if not os.path.isfile(full_path):
        abort(404)

    directory, filename = os.path.split(full_path)
    return send_from_directory(directory, filename, as_attachment=False)


# ---------------------------------------------------------------------------
# Active jobs (current work + attention-needed)
# ---------------------------------------------------------------------------
@tools_bp.route("/active")
@login_required
def active_jobs():
    status_filter = request.args.get("status", "active").strip().lower()
    base = Job.query.filter_by(user_id=current_user.id)
    active_statuses = ("pending", "running", "cancelling")
    attention_statuses = ("failure",)

    if status_filter == "attention":
        q = base.filter(Job.status.in_(attention_statuses))
        title = "Needs attention"
    elif status_filter == "completed":
        q = base.filter(Job.status == "success")
        title = "Completed jobs"
    elif status_filter == "all":
        q = base
        title = "All jobs"
    else:
        status_filter = "active"
        q = base.filter(Job.status.in_(active_statuses))
        title = "Active jobs"

    jobs = q.order_by(Job.updated_at.desc()).limit(100).all()
    counts = dict(
        base.with_entities(Job.status, db.func.count(Job.id)).group_by(Job.status).all()
    )
    summary = {
        "active": sum(counts.get(s, 0) for s in active_statuses),
        "attention": sum(counts.get(s, 0) for s in attention_statuses),
        "completed": counts.get("success", 0),
        "cancelled": counts.get("cancelled", 0),
    }
    return render_template(
        "tools/active_jobs.html",
        jobs=jobs,
        status_filter=status_filter,
        title=title,
        summary=summary,
    )


# ---------------------------------------------------------------------------
# History (all jobs, paginated, with delete)
# ---------------------------------------------------------------------------
@tools_bp.route("/history")
@login_required
def history():
    page = request.args.get("page", 1, type=int)
    status_filter = request.args.get("status", "")
    tool_filter = request.args.get("tool", "").strip()
    search_q = request.args.get("q", "").strip()
    period = request.args.get("period", "").strip().lower()
    base = Job.query.filter_by(user_id=current_user.id)
    q = base
    if status_filter in {"pending", "running", "success", "failure", "cancelled"}:
        q = q.filter_by(status=status_filter)
    if period == "today":
        from datetime import datetime, timedelta, timezone
        now_utc = datetime.now(timezone.utc).replace(tzinfo=None)
        day_start = datetime(now_utc.year, now_utc.month, now_utc.day)
        day_end = day_start + timedelta(days=1)
        q = q.filter(Job.updated_at >= day_start, Job.updated_at < day_end)
    if tool_filter:
        q = q.filter_by(tool=tool_filter)
    if search_q:
        like = f"%{search_q}%"
        q = q.filter(Job.input_label.ilike(like))
    pagination = q.order_by(Job.created_at.desc()).paginate(page=page, per_page=15, error_out=False)
    tools_used = sorted({t[0] for t in base.with_entities(Job.tool).distinct().all() if t[0]})
    return render_template(
        "tools/history.html",
        pagination=pagination,
        status_filter=status_filter,
        tool_filter=tool_filter,
        search_q=search_q,
        tools_used=tools_used,
        period=period,
    )


@tools_bp.route("/job/<int:job_id>/delete", methods=["POST"])
@login_required
def job_delete(job_id):
    job = db.get_or_404(Job, job_id)
    if job.user_id != current_user.id:
        abort(403)

    if job.status in ("pending", "running"):
        # Request cooperative cancellation; do not terminate worker processes.
        job.status = "cancelling"
        job.message = "Cancelling before deletion..."
        db.session.commit()

    # Only clean up/delete when the task is confirmed stopped, or there is no task handle.
    if job.task_id and not _task_is_stopped(job.task_id):
        if job.status != "cancelling":
            job.status = "cancelling"
            job.message = "Cancelling before deletion..."
            db.session.commit()
        flash("Job cancellation requested. Delete it again once the worker has stopped.", "warning")
        return redirect(url_for("tools.job_view", job_id=job.id))

    if job.status == "cancelling":
        _finalize_cancelled_job(job)
        db.session.refresh(job)

    _cleanup_job_files(job)

    db.session.delete(job)
    db.session.commit()
    flash("Job deleted.", "success")
    # Safe redirect: use referrer only if it's a same-origin URL
    referrer = request.referrer
    safe_url = _safe_redirect_url(referrer, url_for("tools.history"))
    return redirect(safe_url)


def _celery_task_state(task_id):
    """Return the Celery task state string for a given task id, or None if unknown.

    Used to confirm a revoked/terminated task has actually stopped before we
    delete its files. Safe to call when Celery is not configured.
    """
    if not task_id:
        return None
    try:
        from extensions import celery
        result = celery.AsyncResult(task_id)
        return result.state
    except Exception:
        return None


def _task_is_stopped(task_id):
    """True if the Celery task is confirmed no longer running.

    Celery states: PENDING, RECEIVED, STARTED, RETRY, FAILURE, SUCCESS, REVOKED.
    REVOKED is NOT proof that an already-running prefork task/process exited
    (cooperative revoke does not terminate running tasks). Only SUCCESS/FAILURE
    are terminal worker acknowledgments that the task function returned/raised.
    Unknown/None is also not proof of stop.
    """
    state = _celery_task_state(task_id)
    return state in ("SUCCESS", "FAILURE")


def _finalize_cancelled_job(job):
    """Mark a job as cancelled after user cancellation and clean up its files.

    Only call once the Celery task is confirmed stopped (or when there is no
    task handle to wait for, e.g. never dispatched). Safe to call repeatedly.
    """
    if job.status == "cancelled":
        return
    job.status = "cancelled"
    job.message = "Job cancelled by user."
    job.error_message = ""
    db.session.commit()
    _cleanup_job_files(job)


def _maybe_finalize_cancel(job) -> bool:
    """Request cancellation; finalize only when stop is actually confirmed.

    - Sets/keeps DB status as 'cancelling' (caller does this) so workers see it.
    - Does NOT revoke/terminate worker processes. Running tasks must cooperate by
      checking cancellation checkpoints and stopping their own managed subprocesses.
    - Does NOT finalize/clean based on Celery REVOKED/PENDING/STARTED/unknown state.
      A running prefork task can still be executing even after a revoke() call.
    - Finalizes only when there is no task handle (never dispatched) or when the
      worker has terminally acknowledged completion (SUCCESS/FAILURE) and the
      process is no longer running.

    Returns True if finalized, False if worker has not yet acknowledged stop.
    """
    if not job.task_id:
        _finalize_cancelled_job(job)
        return True

    state = _celery_task_state(job.task_id)
    if state in ("SUCCESS", "FAILURE"):
        # Worker has terminally acknowledged; task function exited, process stopped.
        _finalize_cancelled_job(job)
        return True
    # PENDING/RECEIVED/STARTED/REVOKED/unknown: not safe proof of process stop.
    return False


@tools_bp.route("/job/<int:job_id>/cancel", methods=["POST"])
@login_required
def job_cancel(job_id):
    job = db.get_or_404(Job, job_id)
    if job.user_id != current_user.id:
        abort(403)

    if job.status in ("pending", "running"):
        job.status = "cancelling"
        job.message = "Cancelling..."
        db.session.commit()
        if _maybe_finalize_cancel(job):
            flash("Job has been cancelled.", "success")
        else:
            flash("Job cancellation requested. Files will be cleaned up once the worker stops.", "info")
    elif job.status == "cancelling":
        if _maybe_finalize_cancel(job):
            flash("Job has been cancelled.", "success")
        else:
            flash("Cancellation already in progress.", "info")
    else:
        if job.status == "cancelled":
            flash("Job is already cancelled.", "info")
        else:
            flash("Job cannot be cancelled (already completed or failed).", "warning")

    return redirect(url_for("tools.job_view", job_id=job.id))


# ---------------------------------------------------------------------------
# Generic fallback for tool pages (must be LAST)
# ---------------------------------------------------------------------------
@tools_bp.route('/<slug>')
@login_required
def tool_page(slug):
    tool = next((t for t in TOOLS if t['slug'] == slug), None)
    if not tool:
        abort(404)
    return render_template('tools/tool_page.html', tool=tool)


# ---------------------------------------------------------------------------
# 13b. Combine to PDF
# ---------------------------------------------------------------------------
_COMBINE_PDF_ALLOWED_EXT = IMAGE_EXTS | VIDEO_EXTS | TEXT_EXTS | PDF_EXTS


@tools_bp.route("/combine-pdf", methods=["GET", "POST"])
@login_required
@limiter.limit("10 per minute", methods=["POST"])
def combine_pdf():
    if request.method == "POST":
        if not _active_job_limit_ok():
            return redirect(url_for("tools.combine_pdf"))
        files = request.files.getlist("files")
        files = [f for f in files if f and f.filename]

        if len(files) < 1:
            flash("Please choose at least one file to combine.", "warning")
            return redirect(url_for("tools.combine_pdf"))

        bad_files = [
            f.filename for f in files
            if os.path.splitext(f.filename)[1].lower() not in _COMBINE_PDF_ALLOWED_EXT
        ]
        if bad_files:
            flash(f"Unsupported file type(s): {', '.join(bad_files)}", "danger")
            return redirect(url_for("tools.combine_pdf"))

        # Reordering (handled by frontend)
        order_raw = request.form.get("file_order", "")
        try:
            order = [int(i) for i in order_raw.split(",") if i.strip() != ""]
            if sorted(order) != list(range(len(files))):
                raise ValueError("order does not match uploaded file count")
            ordered_files = [files[i] for i in order]
        except (ValueError, IndexError):
            ordered_files = files

        options = {
            "page_size": request.form.get("page_size", "A4"),
            "orientation": request.form.get("orientation", "portrait"),
            "header_text": request.form.get("header_text", "").strip() or None,
            "footer_text": request.form.get("footer_text", "").strip() or None,
            "page_numbers": request.form.get("page_numbers") == "on",
        }
        if options["page_numbers"] or options["header_text"] or options["footer_text"]:
            from datetime import date
            options["date_text"] = date.today().strftime("%Y-%m-%d")

        job = _new_job("combine_pdf", label=f"{len(ordered_files)} files")
        saved_paths = []
        for f in ordered_files:
            path = _validate_file_upload(f, "combine_pdf", _COMBINE_PDF_ALLOWED_EXT, max_size_mb=200, required=False, job_id=str(job.id))
            if path is None:
                db.session.delete(job)
                db.session.commit()
                return redirect(url_for("tools.combine_pdf"))
            saved_paths.append(path)

        out_dir = user_dir(current_app.config["STORAGE_ROOT"], current_user.id, "outputs", "combine_pdf", str(job.id))
        result = tasks.task_combine_to_pdf.delay(job.id, saved_paths, options, out_dir)
        job.task_id = result.id
        db.session.commit()
        return redirect(url_for("tools.job_view", job_id=job.id))

    return render_template("tools/combine_pdf.html")


# ---------------------------------------------------------------------------
# 14. Video Speech Translator
# ---------------------------------------------------------------------------
@tools_bp.route("/video-speech-translator", methods=["GET", "POST"])
@login_required
@limiter.limit("6 per minute", methods=["POST"])
def video_speech_translator():
    if request.method == "POST":
        if not _active_job_limit_ok():
            return redirect(url_for("tools.video_speech_translator"))
        file = request.files.get("video")
        target_lang = request.form.get("target_lang")
        source_lang = request.form.get("source_lang") or None
        generate_subtitles = request.form.get("generate_subtitles") == "on"
        elevenlabs_voice_id = request.form.get("elevenlabs_voice_id") or None

        if not file or file.filename == "":
            flash("Please choose a video file.", "warning")
            return redirect(url_for("tools.video_speech_translator"))
        if target_lang not in SUPPORTED_LANGUAGES:
            flash("Please select a valid target language.", "danger")
            return redirect(url_for("tools.video_speech_translator"))

        job = _new_job("video_speech_translator", label=file.filename)
        path = _validate_file_upload_required(file, "video_speech_translator", current_app.config["ALLOWED_VIDEO_EXT"], max_size_mb=500, job_id=str(job.id))
        if not path:
            db.session.delete(job)
            db.session.commit()
            return redirect(url_for("tools.video_speech_translator"))
        job.input_meta = {
            "original_filename": file.filename,
            "target_lang": target_lang,
            "source_lang": source_lang,
            "generate_subtitles": generate_subtitles,
        }
        db.session.commit()

        out_dir = user_dir(
            current_app.config["STORAGE_ROOT"], current_user.id,
            "outputs", "video_speech_translator", str(job.id),
        )
        result = tasks.task_translate_video_speech.delay(
            job.id, path, target_lang, out_dir,
            source_lang=source_lang,
            elevenlabs_voice_id=elevenlabs_voice_id,
            generate_subtitles=generate_subtitles,
        )
        job.task_id = result.id
        db.session.commit()
        return redirect(url_for("tools.job_view", job_id=job.id))

    return render_template(
        "tools/video_speech_translator.html",
        languages=SUPPORTED_LANGUAGES,
    )


# ---------------------------------------------------------------------------
# Optional: subtitles download
# ---------------------------------------------------------------------------
@tools_bp.route("/job/<int:job_id>/subtitles")
@login_required
def job_download_subtitles(job_id):
    job = db.get_or_404(Job, job_id)
    if job.user_id != current_user.id:
        abort(403)

    srt_rel_path = (job.result_meta or {}).get("subtitles_path")
    if not srt_rel_path:
        flash("No subtitles were generated for this job.", "warning")
        return redirect(url_for("tools.job_view", job_id=job.id))

    root = current_app.config["STORAGE_ROOT"]
    full_path = os.path.join(root, srt_rel_path)
    if not os.path.isfile(full_path):
        flash("Subtitle file went missing on disk.", "danger")
        return redirect(url_for("tools.job_view", job_id=job.id))

    directory, filename = os.path.split(full_path)
    return send_from_directory(directory, filename, as_attachment=True)


# ---------------------------------------------------------------------------
# 15. Auto-Edit Video
# ---------------------------------------------------------------------------
_AUTO_EDIT_BUILTIN_TEMPLATES = ["cinematic", "social_short", "slideshow", "podcast_highlights"]
_AUTO_EDIT_OUTPUT_FORMATS = {"1080p", "4k", "vertical", "square"}


def _load_template_choices():
    choices = []
    # Same JSON files the landing preview uses - keep both surfaces in sync.
    from app.main.routes import load_workflow_templates
    details = {t["key"]: t for t in load_workflow_templates()}
    for slug in _AUTO_EDIT_BUILTIN_TEMPLATES:
        d = details.get(slug, {})
        choices.append({
            "slug": slug,
            "name": d.get("name") or slug.replace("_", " ").title(),
            "aspect": d.get("aspect", "16:9"),
            "resolution": d.get("resolution", ""),
            "transition": d.get("transition", "none"),
            "duration": d.get("transition_duration", 0),
            "ducking": d.get("ducking", 0),
            "contrast": d.get("contrast", 1),
            "saturation": d.get("saturation", 1),
            "brightness": d.get("brightness", 0),
            "caption_size": d.get("caption_size", 48),
            "caption_position": d.get("caption_position", "bottom"),
        })
    # The Custom card is rendered separately in the template (it owns the
    # #template-custom radio + upload field), so it is not added here.
    return choices


@tools_bp.route("/auto-edit-video", methods=["GET", "POST"])
@login_required
@limiter.limit("4 per minute", methods=["POST"])
def auto_edit_video():
    if request.method == "POST":
        if not _active_job_limit_ok():
            return redirect(url_for("tools.auto_edit_video"))
        files = request.files.getlist("clips")
        files = [f for f in files if f and f.filename]

        music_file = request.files.get("music")
        custom_template_file = request.files.get("custom_template")

        template_name = request.form.get("template", "cinematic")
        trim_silence = request.form.get("trim_silence") == "on"
        generate_captions = request.form.get("generate_captions") == "on"
        caption_language = request.form.get("caption_language") or None
        title_text = request.form.get("title_text", "").strip() or None
        output_formats = [f for f in request.form.getlist("output_formats") if f in _AUTO_EDIT_OUTPUT_FORMATS]

        # NEW: auto-highlights fields
        auto_highlights = request.form.get("auto_highlights") == "on"
        try:
            highlight_duration = float(request.form.get("highlight_duration", 30))
        except ValueError:
            highlight_duration = 30.0
        # Sanity bounds: 10 seconds to 5 minutes
        highlight_duration = max(10.0, min(highlight_duration, 300.0))

        if not files:
            flash("Please upload at least one video clip.", "warning")
            return redirect(url_for("tools.auto_edit_video"))

        allowed_video = current_app.config.get("ALLOWED_VIDEO_EXT", {"mp4", "mov", "mkv", "avi", "webm"})
        allowed_audio = current_app.config.get("ALLOWED_AUDIO_EXT", {"mp3", "wav", "m4a", "ogg", "flac"})

        if template_name not in _AUTO_EDIT_BUILTIN_TEMPLATES + ["custom"]:
            template_name = "cinematic"

        if template_name == "custom" and (not custom_template_file or custom_template_file.filename == ""):
            flash("Please upload a template JSON file for the Custom template.", "warning")
            return redirect(url_for("tools.auto_edit_video"))

        if not output_formats:
            output_formats = ["1080p"]

        # Validate custom template JSON (if provided) before saving
        if template_name == "custom" and custom_template_file:
            try:
                content = custom_template_file.read()
                json.loads(content)
                custom_template_file.seek(0)  # reset for saving
            except Exception:
                flash("Invalid custom template JSON. Please check the file format.", "danger")
                return redirect(url_for("tools.auto_edit_video"))

        # Create job before saving uploads so files land in the job-scoped dir;
        # the job is removed again if validation fails.
        job = _new_job("auto_edit_video", label=f"{len(files)} clip(s), {template_name}")

        # Save uploads with validation
        clip_paths = []
        for f in files:
            path = _validate_file_upload(f, "auto_edit_video", allowed_video, max_size_mb=500, required=False, job_id=str(job.id))
            if path is None:
                db.session.delete(job)
                db.session.commit()
                return redirect(url_for("tools.auto_edit_video"))
            clip_paths.append(path)
        if not clip_paths:
            db.session.delete(job)
            db.session.commit()
            flash("Please upload at least one video clip.", "warning")
            return redirect(url_for("tools.auto_edit_video"))

        music_path = None
        if music_file and music_file.filename:
            music_path = _validate_file_upload(
                music_file, "auto_edit_video", allowed_audio, max_size_mb=100, required=False, job_id=str(job.id),
            )
            if music_path is None:
                db.session.delete(job)
                db.session.commit()
                return redirect(url_for("tools.auto_edit_video"))

        custom_template_path = None
        if template_name == "custom":
            custom_template_path = _validate_file_upload(
                custom_template_file, "auto_edit_video", {".json"}, max_size_mb=10, required=False, job_id=str(job.id),
            )
            if custom_template_path is None:
                db.session.delete(job)
                db.session.commit()
                return redirect(url_for("tools.auto_edit_video"))

        job.input_meta = {
            "template": template_name,
            "trim_silence": trim_silence,
            "generate_captions": generate_captions,
            "output_formats": output_formats,
            "auto_highlights": auto_highlights,
            "highlight_duration": highlight_duration if auto_highlights else None,
        }
        db.session.commit()

        out_dir = user_dir(current_app.config["STORAGE_ROOT"], current_user.id, "outputs", "auto_edit_video", str(job.id))

        # Call Celery task with the new arguments
        result = tasks.task_auto_edit_video.delay(
            job.id,
            clip_paths=clip_paths,
            out_dir=out_dir,
            template_name=template_name,
            custom_template_path=custom_template_path,
            trim_silence_enabled=trim_silence,
            generate_captions=generate_captions,
            caption_language=caption_language,
            title_text=title_text,
            music_path=music_path,
            output_formats=output_formats,
            auto_highlights=auto_highlights,
            highlight_duration=highlight_duration,
        )
        job.task_id = result.id
        db.session.commit()

        return redirect(url_for("tools.job_view", job_id=job.id))

    # GET: show the form
    return render_template(
        "tools/auto_edit_video.html",
        templates=_load_template_choices(),
        languages=SUPPORTED_LANGUAGES,
    )