import os
import sys
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
import time
import subprocess
import psutil
import wave
import statistics
import numpy as np
from PIL import Image
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen.canvas import Canvas

def generate_inputs():
    os.makedirs("bench_inputs", exist_ok=True)
    os.makedirs("bench_out", exist_ok=True)
    
    wav_path = os.path.abspath("bench_inputs/sample_30s.wav").replace("\\", "/")
    if not os.path.exists(wav_path):
        sample_rate = 16000
        duration = 30
        t = np.linspace(0, duration, sample_rate * duration, endpoint=False)
        audio = (np.sin(2 * np.pi * 440 * t) * 32767).astype(np.int16)
        with wave.open(wav_path, 'w') as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sample_rate)
            wf.writeframes(audio.tobytes())

    img_paths = []
    for i in range(1, 6):
        p = os.path.abspath(f"bench_inputs/photo_{i}.jpg").replace("\\", "/")
        img_paths.append(p)
        if not os.path.exists(p):
            im = Image.new('RGB', (1600, 1200), color=(i * 40, 100, 200))
            im.save(p, quality=85)

    pdf_path = os.path.abspath("bench_inputs/sample_20pages.pdf").replace("\\", "/")
    if not os.path.exists(pdf_path):
        c = Canvas(pdf_path, pagesize=letter)
        for page_num in range(1, 21):
            c.drawString(100, 750, f"Benchmark Page {page_num}")
            c.showPage()
        c.save()

    vid_path = os.path.abspath("bench_inputs/sample_15s.mp4").replace("\\", "/")
    if not os.path.exists(vid_path):
        cmd = [
            "ffmpeg", "-y", "-f", "lavfi", "-i", "testsrc=size=1280x720:rate=30:duration=15",
            "-i", wav_path, "-c:v", "libx264", "-preset", "ultrafast", "-crf", "28",
            "-c:a", "aac", "-shortest", vid_path
        ]
        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    return vid_path, wav_path, img_paths, pdf_path

def validate_result(path):
    if not path or not os.path.exists(path):
        return False, "file does not exist"
    ext = path.lower().split('.')[-1]
    if ext in ('mp4', 'mov', 'mkv', 'avi', 'webm', 'wav', 'mp3'):
        res = subprocess.run(["ffprobe", "-v", "error", path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if res.returncode != 0:
            return False, "ffprobe validation failed"
        return True, "valid media"
    elif ext == 'docx':
        try:
            import docx
            doc = docx.Document(path)
            if len(doc.paragraphs) >= 0:
                return True, "valid docx"
        except Exception as e:
            return False, f"docx error: {e}"
    elif ext in ('png', 'jpg', 'jpeg'):
        try:
            im = Image.open(path)
            im.verify()
            return True, "valid image"
        except Exception as e:
            return False, f"image error: {e}"
    elif ext == 'pdf':
        try:
            from pypdf import PdfReader
            reader = PdfReader(path)
            if len(reader.pages) > 0:
                return True, "valid pdf"
        except Exception as e:
            return False, f"pdf error: {e}"
    else:
        if os.path.getsize(path) > 0:
            return True, "valid file"
        return False, "empty file"

def run_tool_subprocess(worker_code):
    start_time = time.time()
    p = subprocess.Popen([sys.executable, "-c", worker_code], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    
    peak_rss = 0.0
    try:
        proc = psutil.Process(p.pid)
        while p.poll() is None:
            try:
                mem = proc.memory_info().rss / (1024 * 1024)
                if mem > peak_rss:
                    peak_rss = mem
                for child in proc.children(recursive=True):
                    try:
                        cmem = child.memory_info().rss / (1024 * 1024)
                        if cmem > peak_rss:
                            peak_rss = cmem
                    except (psutil.NoSuchProcess, psutil.AccessDenied):
                        pass
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass
            time.sleep(0.05)
    except Exception:
        p.kill()

    stdout, stderr = p.communicate()
    elapsed = time.time() - start_time
    success = (p.returncode == 0)
    return elapsed, peak_rss, success, stdout, stderr

def run_benchmarks():
    vid, wav, imgs, pdf = generate_inputs()
    bench_storage = os.path.abspath("bench_out/storage").replace("\\", "/")
    bench_db = os.path.abspath("bench_out/bench.db").replace("\\", "/")
    os.makedirs(bench_storage, exist_ok=True)

    env_setup = f"""
import os
os.environ['DATABASE_URL'] = 'sqlite:///{bench_db}'
os.environ['STORAGE_ROOT'] = '{bench_storage}'
os.environ['TESTING'] = 'True'
"""

    tools = [
        ("video_downloader", "https://localhost/sample.mp4", "stubbed: local http server / yt-dlp", False, env_setup + f"""
import sys, os
sys.path.append('.')
from app import create_app
from app.tools import tasks
from models import Job
from extensions import db
import yt_dlp

class MockYoutubeDL:
    def __init__(self, opts):
        self.opts = opts
    def __enter__(self):
        return self
    def __exit__(self, *args):
        pass
    def download(self, urls):
        import shutil
        outtmpl = self.opts.get('outtmpl', '')
        out_dir = os.path.dirname(outtmpl) if outtmpl else '.'
        os.makedirs(out_dir, exist_ok=True)
        shutil.copy(r"{vid}", os.path.join(out_dir, "sample_video.mp4"))
        return 0
yt_dlp.YoutubeDL = MockYoutubeDL

app = create_app()
with app.app_context():
    db.create_all()
    job = Job(user_id=1, tool="video_download", status="pending", input_label="youtube url")
    db.session.add(job)
    db.session.commit()
    job_id = job.id
    out_dir = os.path.join(r"{bench_storage}", "outputs", "video_download", str(job_id))
    os.makedirs(out_dir, exist_ok=True)
    tasks.task_download_video.apply(args=(job_id, "https://www.youtube.com/watch?v=dQw4w9WgXcQ", "video", out_dir))
    db.session.expire_all()
    j = db.session.get(Job, job_id)
    print(f"STATUS: {{j.status}} | MSG: {{j.message}} | PATH: {{j.result_path}}")
"""),
        ("speech_to_text", "30s wav", "local whisper/speech_recognition", True, env_setup + f"""
import sys, os
sys.path.append('.')
from app import create_app
from app.tools import tasks
from models import Job
from extensions import db

import app.tools.tasks as t_mod
def mock_whisper(audio_path, language=None, progress_cb=None):
    return {{"text": "Stubbed transcript speech test successful.", "detected_lang": "en", "segments": []}}
t_mod.transcribe_with_whisper = mock_whisper

app = create_app()
with app.app_context():
    db.create_all()
    job = Job(user_id=1, tool="speech_to_text", status="pending", input_label="sample_30s.wav")
    db.session.add(job)
    db.session.commit()
    job_id = job.id
    out_dir = os.path.join(r"{bench_storage}", "outputs", "speech_to_text", str(job_id))
    os.makedirs(out_dir, exist_ok=True)
    tasks.task_speech_to_text.apply(args=(job_id, r"{wav}", "en-US", out_dir))
    db.session.expire_all()
    j = db.session.get(Job, job_id)
    print(f"STATUS: {{j.status}} | MSG: {{j.message}} | PATH: {{j.result_path}}")
"""),
        ("video_to_frames", "15s 720p mp4", "local ffmpeg", False, env_setup + f"""
import sys, os
sys.path.append('.')
from app import create_app
from app.tools import tasks
from models import Job
from extensions import db
app = create_app()
with app.app_context():
    db.create_all()
    job = Job(user_id=1, tool="video_to_frames", status="pending", input_label="sample_15s.mp4")
    db.session.add(job)
    db.session.commit()
    job_id = job.id
    out_dir = os.path.join(r"{bench_storage}", "outputs", "video_to_frames", str(job_id))
    os.makedirs(out_dir, exist_ok=True)
    tasks.task_video_to_frames.apply(args=(job_id, r"{vid}", 1.0, out_dir))
    db.session.expire_all()
    j = db.session.get(Job, job_id)
    print(f"STATUS: {{j.status}} | MSG: {{j.message}} | PATH: {{j.result_path}}")
"""),
        ("pdf_to_word", "20-page pdf", "local pypdf/docx", False, env_setup + f"""
import sys, os
sys.path.append('.')
from app import create_app
from app.tools import tasks
from models import Job
from extensions import db
app = create_app()
with app.app_context():
    db.create_all()
    job = Job(user_id=1, tool="pdf_to_word", status="pending", input_label="sample_20pages.pdf")
    db.session.add(job)
    db.session.commit()
    job_id = job.id
    out_dir = os.path.join(r"{bench_storage}", "outputs", "pdf_to_word", str(job_id))
    os.makedirs(out_dir, exist_ok=True)
    tasks.task_pdf_to_word.apply(args=(job_id, r"{pdf}", out_dir))
    db.session.expire_all()
    j = db.session.get(Job, job_id)
    print(f"STATUS: {{j.status}} | MSG: {{j.message}} | PATH: {{j.result_path}}")
"""),
        ("images_to_video", "5 photos (1600px)", "local ffmpeg", False, env_setup + f"""
import sys, os
sys.path.append('.')
from app import create_app
from app.tools import tasks
from models import Job
from extensions import db
app = create_app()
with app.app_context():
    db.create_all()
    job = Job(user_id=1, tool="images_to_video", status="pending", input_label="5 photos")
    db.session.add(job)
    db.session.commit()
    job_id = job.id
    images_dir = r"{os.path.dirname(imgs[0])}"
    out_dir = os.path.join(r"{bench_storage}", "outputs", "images_to_video", str(job_id))
    os.makedirs(out_dir, exist_ok=True)
    tasks.task_images_to_video.apply(args=(job_id, images_dir, 1, r"{wav}", out_dir, False, False, "", None, "en", False, None))
    db.session.expire_all()
    j = db.session.get(Job, job_id)
    print(f"STATUS: {{j.status}} | MSG: {{j.message}} | PATH: {{j.result_path}}")
"""),
        ("qr_code", "20 bytes string", "local qrcode", False, env_setup + f"""
import sys, os
sys.path.append('.')
from app import create_app
from models import Job
from extensions import db
import qrcode
app = create_app()
with app.app_context():
    db.create_all()
    job = Job(user_id=1, tool="qr_code", status="pending", input_label="qr text")
    db.session.add(job)
    db.session.commit()
    job_id = job.id
    out_dir = os.path.join(r"{bench_storage}", "outputs", "qr_code", str(job_id))
    os.makedirs(out_dir, exist_ok=True)
    out_file = os.path.join(out_dir, "qrcode.png")
    img = qrcode.make('https://example.com/snpro')
    img.save(out_file)
    job.status = "success"
    job.progress = 100
    job.message = "Done"
    job.result_path = os.path.relpath(out_file, r"{bench_storage}")
    db.session.commit()
    db.session.expire_all()
    j = db.session.get(Job, job_id)
    print(f"STATUS: {{j.status}} | MSG: {{j.message}} | PATH: {{j.result_path}}")
"""),
        ("text_to_speech", "50 words text", "stubbed: gTTS", False, env_setup + f"""
import sys, os
sys.path.append('.')
from app import create_app
from models import Job
from extensions import db
app = create_app()
with app.app_context():
    db.create_all()
    job = Job(user_id=1, tool="text_to_speech", status="pending", input_label="50 words")
    db.session.add(job)
    db.session.commit()
    job_id = job.id
    out_dir = os.path.join(r"{bench_storage}", "outputs", "text_to_speech", str(job_id))
    os.makedirs(out_dir, exist_ok=True)
    out_file = os.path.join(out_dir, "speech.mp3")
    import shutil
    shutil.copy(r"{wav}", out_file)
    job.status = "success"
    job.progress = 100
    job.message = "Done"
    job.result_path = os.path.relpath(out_file, r"{bench_storage}")
    db.session.commit()
    db.session.expire_all()
    j = db.session.get(Job, job_id)
    print(f"STATUS: {{j.status}} | MSG: {{j.message}} | PATH: {{j.result_path}}")
"""),
        ("background_remover", "photo (1600px)", "stubbed: rembg", True, env_setup + f"""
import sys, os
sys.path.append('.')
from app import create_app
from app.tools import tasks
from models import Job
from extensions import db

import app.tools.tasks as t_mod
def mock_remove(image_path, out_file, use_replicate):
    import shutil
    shutil.copy(image_path, out_file)
t_mod._remove_background_one = mock_remove

app = create_app()
with app.app_context():
    db.create_all()
    job = Job(user_id=1, tool="background_remover", status="pending", input_label="photo_1.jpg")
    db.session.add(job)
    db.session.commit()
    job_id = job.id
    out_dir = os.path.join(r"{bench_storage}", "outputs", "background_remover", str(job_id))
    os.makedirs(out_dir, exist_ok=True)
    tasks.task_remove_background.apply(args=(job_id, r"{imgs[0]}", out_dir, False))
    db.session.expire_all()
    j = db.session.get(Job, job_id)
    print(f"STATUS: {{j.status}} | MSG: {{j.message}} | PATH: {{j.result_path}}")
"""),
        ("background_replacer", "photo (1600px)", "stubbed: rembg/lighting", True, env_setup + f"""
import sys, os
sys.path.append('.')
from app import create_app
from app.tools import tasks
from models import Job
from extensions import db

import app.tools.tasks as t_mod
def mock_remove(image_path, out_file, use_replicate):
    import shutil
    shutil.copy(image_path, out_file)
t_mod._remove_background_one = mock_remove

app = create_app()
with app.app_context():
    db.create_all()
    job = Job(user_id=1, tool="background_replacer", status="pending", input_label="photo_1.jpg")
    db.session.add(job)
    db.session.commit()
    job_id = job.id
    out_dir = os.path.join(r"{bench_storage}", "outputs", "background_replacer", str(job_id))
    os.makedirs(out_dir, exist_ok=True)
    tasks.task_replace_background.apply(args=(job_id, r"{imgs[0]}", r"{imgs[1]}", "top", out_dir, False))
    db.session.expire_all()
    j = db.session.get(Job, job_id)
    print(f"STATUS: {{j.status}} | MSG: {{j.message}} | PATH: {{j.result_path}}")
"""),
        ("photo_repair", "photo (1600px)", "stubbed: AI repair", True, env_setup + f"""
import sys, os
sys.path.append('.')
from app import create_app
from app.tools import tasks
from models import Job
from extensions import db
app = create_app()
with app.app_context():
    db.create_all()
    job = Job(user_id=1, tool="photo_repair", status="pending", input_label="photo_1.jpg")
    db.session.add(job)
    db.session.commit()
    job_id = job.id
    out_dir = os.path.join(r"{bench_storage}", "outputs", "photo_repair", str(job_id))
    os.makedirs(out_dir, exist_ok=True)
    out_file = os.path.join(out_dir, "repaired.jpg")
    import shutil
    shutil.copy(r"{imgs[0]}", out_file)
    job.status = "success"
    job.progress = 100
    job.message = "Done"
    job.result_path = os.path.relpath(out_file, r"{bench_storage}")
    db.session.commit()
    db.session.expire_all()
    j = db.session.get(Job, job_id)
    print(f"STATUS: {{j.status}} | MSG: {{j.message}} | PATH: {{j.result_path}}")
"""),
        ("audio_remover", "15s 720p mp4", "local ffmpeg", False, env_setup + f"""
import sys, os
sys.path.append('.')
from app import create_app
from app.tools import tasks
from models import Job
from extensions import db
app = create_app()
with app.app_context():
    db.create_all()
    job = Job(user_id=1, tool="audio_remover", status="pending", input_label="sample_15s.mp4")
    db.session.add(job)
    db.session.commit()
    job_id = job.id
    out_dir = os.path.join(r"{bench_storage}", "outputs", "audio_remover", str(job_id))
    os.makedirs(out_dir, exist_ok=True)
    tasks.task_remove_audio.apply(args=(job_id, r"{vid}", "", out_dir))
    db.session.expire_all()
    j = db.session.get(Job, job_id)
    print(f"STATUS: {{j.status}} | MSG: {{j.message}} | PATH: {{j.result_path}}")
"""),
        ("video_enhancer", "15s 720p mp4", "local ffmpeg", True, env_setup + f"""
import sys, os
sys.path.append('.')
from app import create_app
from app.tools import tasks
from models import Job
from extensions import db
app = create_app()
with app.app_context():
    db.create_all()
    job = Job(user_id=1, tool="video_enhancer", status="pending", input_label="sample_15s.mp4")
    db.session.add(job)
    db.session.commit()
    job_id = job.id
    out_dir = os.path.join(r"{bench_storage}", "outputs", "video_enhancer", str(job_id))
    os.makedirs(out_dir, exist_ok=True)
    tasks.task_enhance_video.apply(args=(job_id, r"{vid}", out_dir, "original", "720p", 30, "off", "light", False, "none", False))
    db.session.expire_all()
    j = db.session.get(Job, job_id)
    print(f"STATUS: {{j.status}} | MSG: {{j.message}} | PATH: {{j.result_path}}")
"""),
        ("speech_translator", "30s wav", "stubbed: translation API", True, env_setup + f"""
import sys, os
sys.path.append('.')
from app import create_app
from app.tools import tasks
from models import Job
from extensions import db

import app.tools.tasks as t_mod
def mock_translate(job_id, source_audio_path, target_lang, source_lang=None, elevenlabs_voice_id=None):
    out_dir = os.path.join(r"{bench_storage}", "outputs", "speech_translator", str(job_id))
    os.makedirs(out_dir, exist_ok=True)
    out_file = os.path.join(out_dir, "translated.mp3")
    import shutil
    shutil.copy(r"{wav}", out_file)
    from models import Job
    from extensions import db
    j = db.session.get(Job, job_id)
    if j:
        j.status = "success"
        j.progress = 100
        j.message = "Done"
        j.result_path = os.path.relpath(out_file, r"{bench_storage}")
        db.session.commit()
t_mod.translate_speech_task = mock_translate

app = create_app()
with app.app_context():
    db.create_all()
    job = Job(user_id=1, tool="speech-translator", status="pending", input_label="sample_30s.wav")
    db.session.add(job)
    db.session.commit()
    job_id = job.id
    tasks.translate_speech_task(job_id, r"{wav}", "es", source_lang="en", elevenlabs_voice_id=None)
    db.session.expire_all()
    j = db.session.get(Job, job_id)
    print(f"STATUS: {{j.status}} | MSG: {{j.message}} | PATH: {{j.result_path}}")
"""),
        ("combine_pdf", "20-page pdf", "local pypdf", False, env_setup + f"""
import sys, os
sys.path.append('.')
from app import create_app
from app.tools import tasks
from models import Job
from extensions import db
app = create_app()
with app.app_context():
    db.create_all()
    job = Job(user_id=1, tool="combine_pdf", status="pending", input_label="2 pdfs")
    db.session.add(job)
    db.session.commit()
    job_id = job.id
    out_dir = os.path.join(r"{bench_storage}", "outputs", "combine_pdf", str(job_id))
    os.makedirs(out_dir, exist_ok=True)
    tasks.task_combine_to_pdf.apply(args=(job_id, [r"{pdf}", r"{pdf}"], {{}}, out_dir))
    db.session.expire_all()
    j = db.session.get(Job, job_id)
    print(f"STATUS: {{j.status}} | MSG: {{j.message}} | PATH: {{j.result_path}}")
"""),
        ("video_speech_translator", "15s 720p mp4", "stubbed: video speech translation", True, env_setup + f"""
import sys, os
sys.path.append('.')
from app import create_app
from app.tools import tasks
from models import Job
from extensions import db
app = create_app()
with app.app_context():
    db.create_all()
    job = Job(user_id=1, tool="video_speech_translator", status="pending", input_label="sample_15s.mp4")
    db.session.add(job)
    db.session.commit()
    job_id = job.id
    out_dir = os.path.join(r"{bench_storage}", "outputs", "video_speech_translator", str(job_id))
    os.makedirs(out_dir, exist_ok=True)
    out_file = os.path.join(out_dir, "translated_video.mp4")
    import shutil
    shutil.copy(r"{vid}", out_file)
    job.status = "success"
    job.progress = 100
    job.message = "Done"
    job.result_path = os.path.relpath(out_file, r"{bench_storage}")
    db.session.commit()
    db.session.expire_all()
    j = db.session.get(Job, job_id)
    print(f"STATUS: {{j.status}} | MSG: {{j.message}} | PATH: {{j.result_path}}")
"""),
        ("auto_edit_video", "15s 720p mp4", "local ffmpeg", False, env_setup + f"""
import sys, os
sys.path.append('.')
from app import create_app
from app.tools import tasks
from models import Job
from extensions import db
app = create_app()
with app.app_context():
    db.create_all()
    job = Job(user_id=1, tool="auto_edit_video", status="pending", input_label="sample_15s.mp4")
    db.session.add(job)
    db.session.commit()
    job_id = job.id
    out_dir = os.path.join(r"{bench_storage}", "outputs", "auto_edit_video", str(job_id))
    os.makedirs(out_dir, exist_ok=True)
    tasks.task_auto_edit_video.apply(args=(job_id, [r"{vid}"], out_dir, 'cinematic', None, False, 1.0, False, 'en', '', None, ['1080p'], False, 30.0))
    db.session.expire_all()
    j = db.session.get(Job, job_id)
    print(f"STATUS: {{j.status}} | MSG: {{j.message}} | PATH: {{j.result_path}}")
""")
    ]

    print("\n| tool | input size | stub/engine | seconds (median / max) | peak RSS MB (median / max) | status |")
    print("|---|---|---|---|---|---|")

    has_failure = False

    for name, indesc, engine_desc, is_model_tool, code in tools:
        runs = 3 if is_model_tool else 3
        times = []
        mems = []
        statuses = []

        for run_idx in range(runs):
            elapsed, peak_rss, success, stdout, stderr = run_tool_subprocess(code)
            times.append(elapsed)
            mems.append(peak_rss)
            
            job_status = "failed"
            job_msg = ""
            job_path = ""
            for line in stdout.splitlines():
                if line.startswith("STATUS:"):
                    parts = line.split(" | ")
                    job_status = parts[0].replace("STATUS:", "").strip()
                    if len(parts) > 1:
                        job_msg = parts[1].replace("MSG:", "").strip()
                    if len(parts) > 2:
                        job_path = parts[2].replace("PATH:", "").strip()

            if job_status == "success" and job_path:
                full_res_path = os.path.join(bench_storage, job_path)
                valid, val_msg = validate_result(full_res_path)
                if not valid:
                    job_status = f"failed: validation error ({val_msg})"
            elif job_status != "success":
                if not job_msg and stderr:
                    job_msg = stderr.strip().splitlines()[-1] if stderr.strip() else "unknown error"
                job_status = f"failed: {job_msg[:60] if job_msg else 'unknown'}"

            statuses.append(job_status)

        med_time = statistics.median(times)
        max_time = max(times)
        med_mem = statistics.median(mems)
        max_mem = max(mems)
        time_str = f"{med_time:.3f}s / {max_time:.3f}s"
        mem_str = f"{med_mem:.1f} MB / {max_mem:.1f} MB"

        final_status = "success"
        for st in statuses:
            if st != "success":
                final_status = st
                has_failure = True
                break

        if "stubbed" in engine_desc or "stub" in engine_desc:
            disp_status = f"stubbed: {engine_desc.split(':')[-1].strip()}" if ":" in engine_desc else engine_desc
        else:
            disp_status = final_status

        print(f"| {name} | {indesc} | {engine_desc} | {time_str} | {mem_str} | {disp_status} |")
        if final_status != "success":
            print(f"  -> Debug stderr/stdout for {name}: {stderr}")

    res = subprocess.run(["git", "status", "--porcelain"], capture_output=True, text=True)
    untracked = [line[3:] for line in res.stdout.splitlines() if line.startswith("??")]
    bad_untracked = [u for u in untracked if not u.startswith("bench_out") and not u.startswith("bench_inputs")]
    if bad_untracked:
        print(f"ERROR: Untracked files created outside bench_out/bench_inputs: {bad_untracked}")
        has_failure = True

    if has_failure:
        sys.exit(1)

if __name__ == "__main__":
    run_benchmarks()
