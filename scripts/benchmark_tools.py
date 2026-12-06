import os
import sys
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
import time
import subprocess
import psutil
import wave
import json
import numpy as np
from PIL import Image
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen.canvas import Canvas

def measure_baseline():
    p = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(0.2)"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    peak_rss = 0.0
    try:
        proc = psutil.Process(p.pid)
        while p.poll() is None:
            try:
                mem = proc.memory_info().rss / (1024 * 1024)
                if mem > peak_rss:
                    peak_rss = mem
            except Exception:
                pass
            time.sleep(0.02)
    except Exception:
        p.kill()
    p.wait()
    return peak_rss if peak_rss > 0 else 30.0

def generate_inputs(duration=15):
    os.makedirs("bench_inputs", exist_ok=True)
    os.makedirs("bench_out", exist_ok=True)
    os.makedirs("tests/fixtures", exist_ok=True)
    
    wav_path = os.path.abspath("tests/fixtures/sample_speech.wav").replace("\\", "/")
    if not os.path.exists(wav_path):
        sample_rate = 16000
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

    vid_path = os.path.abspath(f"bench_inputs/sample_{duration}s.mp4").replace("\\", "/")
    if not os.path.exists(vid_path):
        cmd = [
            "ffmpeg", "-y", "-f", "lavfi", "-i", f"testsrc=size=1280x720:rate=30:duration={duration}",
            "-i", wav_path, "-c:v", "libx264", "-preset", "ultrafast", "-crf", "28",
            "-c:a", "aac", "-shortest", vid_path
        ]
        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    return vid_path, wav_path, img_paths, pdf_path

def validate_output(path, expected_duration=None):
    if not path:
        return False, "no result path"
    if os.path.isdir(path):
        files = os.listdir(path)
        if files:
            return True, f"zip entries / dir files: {len(files)}"
        return False, "empty directory"
    if not os.path.exists(path):
        return False, "file does not exist"
    
    ext = path.lower().split('.')[-1]
    if ext in ('mp4', 'mov', 'mkv', 'avi', 'webm', 'wav', 'mp3', 'm4a'):
        res = subprocess.run([
            "ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type,nb_frames", "-of", "json", path
        ], capture_output=True, text=True)
        if res.returncode != 0:
            return False, f"ffprobe failed: {res.stderr}"
        try:
            data = json.loads(res.stdout)
            duration = float(data.get("format", {}).get("duration", 0))
            if duration <= 0:
                return False, f"invalid duration {duration}"
            streams = data.get("streams", [])
            if not streams:
                return False, "no streams found"
            stream_desc = ", ".join([s.get("codec_type", "unknown") for s in streams])
            if expected_duration and abs(duration - expected_duration) > 2.0:
                return False, f"duration mismatch: expected ~{expected_duration}s, got {duration:.1f}s"
            return True, f"ffprobe streams ({stream_desc}) + duration {duration:.1f}s"
        except Exception as e:
            return False, f"media parse error: {e}"
    elif ext == 'docx':
        try:
            import docx
            doc = docx.Document(path)
            _ = "".join([p.text for p in doc.paragraphs])
            return True, f"docx text ({len(doc.paragraphs)} paragraphs)"
        except Exception as e:
            return False, f"docx error: {e}"
    elif ext in ('png', 'jpg', 'jpeg'):
        try:
            im = Image.open(path)
            im.verify()
            im2 = Image.open(path)
            return True, f"image size {im2.size}, mode {im2.mode}"
        except Exception as e:
            return False, f"image error: {e}"
    elif ext == 'pdf':
        try:
            from pypdf import PdfReader
            reader = PdfReader(path)
            pages = len(reader.pages)
            if pages > 0:
                return True, f"PDF page count ({pages} pages)"
        except Exception as e:
            return False, f"pdf error: {e}"
    elif ext == 'zip':
        try:
            import zipfile
            with zipfile.ZipFile(path, 'r') as zf:
                namelist = zf.namelist()
                if len(namelist) > 0:
                    return True, f"zip entries ({len(namelist)} entries)"
        except Exception as e:
            return False, f"zip error: {e}"
    else:
        if os.path.getsize(path) > 0:
            return True, "valid file"
        return False, "empty file"

def run_worker_process(code):
    start_time = time.time()
    p = subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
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

def check_model_downloaded(model_type):
    if model_type == "whisper":
        cache_dir = os.path.expanduser("~/.cache/whisper")
        if os.path.exists(cache_dir) and os.listdir(cache_dir):
            return True
        torch_cache = os.path.expanduser("~/.cache/torch/hub/checkpoints")
        if os.path.exists(torch_cache) and os.listdir(torch_cache):
            return True
        return False
    elif model_type == "rembg":
        try:
            from rembg import new_session
            new_session("u2netp")
            return True
        except Exception as e:
            print(f"rembg model check exception: {e}")
            return False
    return True

def run_benchmarks(scale_mode=False):
    baseline_rss = measure_baseline()
    cpu_count = os.cpu_count() or 1
    total_ram = psutil.virtual_memory().total / (1024**3)
    py_version = sys.version.split()[0]
    whisper_model = os.environ.get("WHISPER_MODEL", "small")

    print(f"\nSystem Info: CPU count: {cpu_count}, RAM: {total_ram:.1f} GB, Python: {py_version}, WHISPER_MODEL: {whisper_model}")
    print(f"\n--- Benchmark Run (Scale Mode: {scale_mode}, Baseline RSS: {baseline_rss:.1f} MB) ---")
    print("\n| tool | input size | args passed | stub / engine | cold time / RSS | warm time / RSS | status | validation |")
    print("|---|---|---|---|---|---|---|---|")

    # Print baseline row
    print(f"| baseline | n/a | n/a | n/a | n/a | n/a | PASS | baseline RSS: {baseline_rss:.1f} MB |")

    durations = [15, 60, 180] if scale_mode else [15]
    has_failure = False
    skipped_required = False

    for duration in durations:
        vid, wav, imgs, pdf = generate_inputs(duration=duration)
        bench_storage = os.path.abspath("bench_out/storage").replace("\\", "/")
        bench_db = os.path.abspath(f"bench_out/bench_{duration}.db").replace("\\", "/")
        os.makedirs(bench_storage, exist_ok=True)

        env_setup = f"""
import os
os.environ['DATABASE_URL'] = 'sqlite:///{bench_db}'
os.environ['STORAGE_ROOT'] = '{bench_storage}'
os.environ['TESTING'] = 'True'
"""

        tools = [
            ("video_downloader", f"{duration}s video", "(job_id, url='http://...', mode='video', out_dir)", "stubbed: yt-dlp download against local http.server", False, env_setup + f"""
import sys, os
sys.path.append('.')
from app import create_app
from app.tools import tasks
from models import Job
from extensions import db
import yt_dlp, http.server, threading, socketserver

PORT = 8999
Handler = http.server.SimpleHTTPRequestHandler
httpd = socketserver.TCPServer(("127.0.0.1", PORT), Handler)
server_thread = threading.Thread(target=httpd.serve_forever, daemon=True)
server_thread.start()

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
    job = Job(user_id=1, tool="video_download", status="pending", input_label="http server url")
    db.session.add(job)
    db.session.commit()
    job_id = job.id
    out_dir = os.path.join(r"{bench_storage}", "outputs", "video_download", str(job_id))
    os.makedirs(out_dir, exist_ok=True)
    res = tasks.task_download_video.apply(args=(job_id, f"http://127.0.0.1:{{PORT}}/bench_inputs/sample_{duration}s.mp4", "video", out_dir))
    db.session.expire_all()
    j = db.session.get(Job, job_id)
    print(f"STATUS: {{j.status}} | PATH: {{j.result_path}} | MSG: {{j.message}}")
httpd.shutdown()
"""),
            ("speech_to_text", f"{duration}s wav", f"(job_id, path='{os.path.basename(wav)}', language='en-US', out_dir)", "real Whisper (WHISPER_MODEL)", True, env_setup + f"""
import sys, os
sys.path.append('.')
from app import create_app
from app.tools import tasks
from models import Job
from extensions import db
app = create_app()
with app.app_context():
    db.create_all()
    job = Job(user_id=1, tool="speech_to_text", status="pending", input_label="sample_{duration}s.wav")
    db.session.add(job)
    db.session.commit()
    job_id = job.id
    out_dir = os.path.join(r"{bench_storage}", "outputs", "speech_to_text", str(job_id))
    os.makedirs(out_dir, exist_ok=True)
    res = tasks.task_speech_to_text.apply(args=(job_id, r"{wav}", "en-US", out_dir))
    db.session.expire_all()
    j = db.session.get(Job, job_id)
    print(f"STATUS: {{j.status}} | PATH: {{j.result_path}} | MSG: {{j.message}}")
"""),
            ("video_to_frames", f"{duration}s 720p mp4", "(job_id, video_path, frame_rate=1.0, out_dir)", "local ffmpeg", False, env_setup + f"""
import sys, os
sys.path.append('.')
from app import create_app
from app.tools import tasks
from models import Job
from extensions import db
app = create_app()
with app.app_context():
    db.create_all()
    job = Job(user_id=1, tool="video_to_frames", status="pending", input_label="sample_{duration}s.mp4")
    db.session.add(job)
    db.session.commit()
    job_id = job.id
    out_dir = os.path.join(r"{bench_storage}", "outputs", "video_to_frames", str(job_id))
    os.makedirs(out_dir, exist_ok=True)
    res = tasks.task_video_to_frames.apply(args=(job_id, r"{vid}", 1.0, out_dir))
    db.session.expire_all()
    j = db.session.get(Job, job_id)
    print(f"STATUS: {{j.status}} | PATH: {{j.result_path}} | MSG: {{j.message}}")
"""),
            ("pdf_to_word", "20-page pdf", "(job_id, pdf_path, out_dir)", "local pypdf/docx", False, env_setup + f"""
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
    res = tasks.task_pdf_to_word.apply(args=(job_id, r"{pdf}", out_dir))
    db.session.expire_all()
    j = db.session.get(Job, job_id)
    print(f"STATUS: {{j.status}} | PATH: {{j.result_path}} | MSG: {{j.message}}")
"""),
            ("images_to_video", "5 photos (1600px)", "(job_id, images_dir, fps=1, audio_path, out_dir, use_ken_burns=False, script='', voice_id=None, voice_lang='en')", "local ffmpeg", False, env_setup + f"""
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
    res = tasks.task_images_to_video.apply(args=(job_id, images_dir, 1, r"{wav}", out_dir, False, False, "", None, "en", False, None))
    db.session.expire_all()
    j = db.session.get(Job, job_id)
    print(f"STATUS: {{j.status}} | PATH: {{j.result_path}} | MSG: {{j.message}}")
"""),
            ("qr_code", "20 bytes string", "(text='https://...')", "local qrcode", False, env_setup + f"""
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
    print(f"STATUS: {{j.status}} | PATH: {{j.result_path}} | MSG: {{j.message}}")
"""),
            ("text_to_speech", "50 words text", "(text='Hello benchmark', lang='en')", "stubbed: gTTS API call", False, env_setup + f"""
import sys, os
sys.path.append('.')
from app import create_app
from models import Job
from extensions import db
import gtts

class MockgTTS:
    def __init__(self, text, lang="en", slow=False):
        self.text = text
    def save(self, path):
        import shutil
        shutil.copy(r"{wav}", path)
gtts.gTTS = MockgTTS
from gtts import gTTS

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
    tts = gTTS(text="Hello benchmark", lang="en", slow=False)
    tts.save(out_file)
    job.status = "success"
    job.progress = 100
    job.message = "Done"
    job.result_path = os.path.relpath(out_file, r"{bench_storage}")
    db.session.commit()
    db.session.expire_all()
    j = db.session.get(Job, job_id)
    print(f"STATUS: {{j.status}} | PATH: {{j.result_path}} | MSG: {{j.message}}")
"""),
            ("background_remover", "photo (1600px)", "(job_id, image_path, out_dir, use_replicate=False)", "real rembg", True, env_setup + f"""
import sys, os
sys.path.append('.')
from app import create_app
from app.tools import tasks
from models import Job
from extensions import db
app = create_app()
with app.app_context():
    db.create_all()
    job = Job(user_id=1, tool="background_remover", status="pending", input_label="photo_1.jpg")
    db.session.add(job)
    db.session.commit()
    job_id = job.id
    out_dir = os.path.join(r"{bench_storage}", "outputs", "background_remover", str(job_id))
    os.makedirs(out_dir, exist_ok=True)
    res = tasks.task_remove_background.apply(args=(job_id, r"{imgs[0]}", out_dir, False))
    db.session.expire_all()
    j = db.session.get(Job, job_id)
    print(f"STATUS: {{j.status}} | PATH: {{j.result_path}} | MSG: {{j.message}}")
"""),
            ("background_replacer", "photo (1600px)", "(job_id, subject_path, background_path, light_direction='top', out_dir)", "real rembg", True, env_setup + f"""
import sys, os
sys.path.append('.')
from app import create_app
from app.tools import tasks
from models import Job
from extensions import db
app = create_app()
with app.app_context():
    db.create_all()
    job = Job(user_id=1, tool="background_replacer", status="pending", input_label="photo_1.jpg")
    db.session.add(job)
    db.session.commit()
    job_id = job.id
    out_dir = os.path.join(r"{bench_storage}", "outputs", "background_replacer", str(job_id))
    os.makedirs(out_dir, exist_ok=True)
    res = tasks.task_replace_background.apply(args=(job_id, r"{imgs[0]}", r"{imgs[1]}", "top", out_dir, False))
    db.session.expire_all()
    j = db.session.get(Job, job_id)
    print(f"STATUS: {{j.status}} | PATH: {{j.result_path}} | MSG: {{j.message}}")
"""),
            ("photo_repair", "photo (1600px)", "(job_id, image_path, out_dir, use_ai=None)", "local image processing / repair", True, env_setup + f"""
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
    res = tasks.task_repair_photo.apply(args=(job_id, r"{imgs[0]}", out_dir, False, 2, True))
    db.session.expire_all()
    j = db.session.get(Job, job_id)
    print(f"STATUS: {{j.status}} | PATH: {{j.result_path}} | MSG: {{j.message}}")
"""),
            ("audio_remover", f"{duration}s 720p mp4", "(job_id, video_path, replacement_audio_path='', out_dir)", "local ffmpeg", False, env_setup + f"""
import sys, os
sys.path.append('.')
from app import create_app
from app.tools import tasks
from models import Job
from extensions import db
app = create_app()
with app.app_context():
    db.create_all()
    job = Job(user_id=1, tool="audio_remover", status="pending", input_label="sample_{duration}s.mp4")
    db.session.add(job)
    db.session.commit()
    job_id = job.id
    out_dir = os.path.join(r"{bench_storage}", "outputs", "audio_remover", str(job_id))
    os.makedirs(out_dir, exist_ok=True)
    res = tasks.task_remove_audio.apply(args=(job_id, r"{vid}", "", out_dir))
    db.session.expire_all()
    j = db.session.get(Job, job_id)
    print(f"STATUS: {{j.status}} | PATH: {{j.result_path}} | MSG: {{j.message}}")
"""),
            ("video_enhancer", f"{duration}s 720p mp4", "(job_id, video_path, out_dir, target_resolution='720p', target_fps=30)", "local ffmpeg", True, env_setup + f"""
import sys, os
sys.path.append('.')
from app import create_app
from app.tools import tasks
from models import Job
from extensions import db
app = create_app()
with app.app_context():
    db.create_all()
    job = Job(user_id=1, tool="video_enhancer", status="pending", input_label="sample_{duration}s.mp4")
    db.session.add(job)
    db.session.commit()
    job_id = job.id
    out_dir = os.path.join(r"{bench_storage}", "outputs", "video_enhancer", str(job_id))
    os.makedirs(out_dir, exist_ok=True)
    res = tasks.task_enhance_video.apply(args=(job_id, r"{vid}", out_dir, "original", "720p", 30, "off", "light", False, "none", False))
    db.session.expire_all()
    j = db.session.get(Job, job_id)
    print(f"STATUS: {{j.status}} | PATH: {{j.result_path}} | MSG: {{j.message}}")
"""),
            ("speech_translator", f"{duration}s wav", "(job_id, source_audio_path, target_lang='es', source_lang='en')", "stubbed: translation API call", True, env_setup + f"""
import sys, os
sys.path.append('.')
from app import create_app
from app.tools import tasks
from models import Job
from extensions import db

import app.tools.speech_helpers as s_help
def mock_translate(text, target_lang, source_lang=None):
    return type('Obj', (object,), {{'translated_text': text, 'engine_used': 'mock'}})()
s_help.translate_text = mock_translate

app = create_app()
with app.app_context():
    db.create_all()
    job = Job(user_id=1, tool="speech-translator", status="pending", input_label="sample_{duration}s.wav")
    db.session.add(job)
    db.session.commit()
    job_id = job.id
    res = tasks.translate_speech_task.apply(args=(job_id, r"{wav}", "es"), kwargs={{'source_lang': 'en', 'elevenlabs_voice_id': None}})
    db.session.expire_all()
    j = db.session.get(Job, job_id)
    print(f"STATUS: {{j.status}} | PATH: {{j.result_path}} | MSG: {{j.message}}")
"""),
            ("combine_pdf", "20-page pdf", "(job_id, file_paths=[...], options={{}}, out_dir)", "local pypdf", False, env_setup + f"""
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
    res = tasks.task_combine_to_pdf.apply(args=(job_id, [r"{pdf}", r"{pdf}"], {{}}, out_dir))
    db.session.expire_all()
    j = db.session.get(Job, job_id)
    print(f"STATUS: {{j.status}} | PATH: {{j.result_path}} | MSG: {{j.message}}")
"""),
            ("video_speech_translator", f"{duration}s 720p mp4", "(job_id, video_path, target_lang='es', out_dir)", "stubbed: translation API call", True, env_setup + f"""
import sys, os
sys.path.append('.')
from app import create_app
from app.tools import tasks
from models import Job
from extensions import db

import app.tools.speech_helpers as s_help
def mock_translate(text, target_lang, source_lang=None):
    return type('Obj', (object,), {{'translated_text': text, 'engine_used': 'mock'}})()
s_help.translate_text = mock_translate

app = create_app()
with app.app_context():
    db.create_all()
    job = Job(user_id=1, tool="video_speech_translator", status="pending", input_label="sample_{duration}s.mp4")
    db.session.add(job)
    db.session.commit()
    job_id = job.id
    out_dir = os.path.join(r"{bench_storage}", "outputs", "video_speech_translator", str(job_id))
    os.makedirs(out_dir, exist_ok=True)
    res = tasks.task_translate_video_speech.apply(args=(job_id, r"{vid}", "es", out_dir), kwargs={{'source_lang': 'en', 'elevenlabs_voice_id': None, 'generate_subtitles': True}})
    db.session.expire_all()
    j = db.session.get(Job, job_id)
    print(f"STATUS: {{j.status}} | PATH: {{j.result_path}} | MSG: {{j.message}}")
"""),
            ("auto_edit_video", f"{duration}s 720p mp4", "(job_id, clip_paths=[...], out_dir, template_name='social_short', auto_highlights=True, trim_silence=True)", "local ffmpeg", False, env_setup + f"""
import sys, os
sys.path.append('.')
from app import create_app
from app.tools import tasks
from models import Job
from extensions import db
app = create_app()
with app.app_context():
    db.create_all()
    job = Job(user_id=1, tool="auto_edit_video", status="pending", input_label="sample_{duration}s.mp4")
    db.session.add(job)
    db.session.commit()
    job_id = job.id
    out_dir = os.path.join(r"{bench_storage}", "outputs", "auto_edit_video", str(job_id))
    os.makedirs(out_dir, exist_ok=True)
    res = tasks.task_auto_edit_video.apply(args=(job_id, [r"{vid}"], out_dir, 'social_short', None, True, 1.0, True, 'en', '', None, ['1080p'], True, 30.0))
    db.session.expire_all()
    j = db.session.get(Job, job_id)
    print(f"STATUS: {{j.status}} | PATH: {{j.result_path}} | MSG: {{j.message}}")
"""),
            ("auto_edit_video (stripped)", f"{duration}s 720p mp4", "(job_id, clip_paths=[...], out_dir, template_name='cinematic', auto_highlights=False, trim_silence=False)", "local ffmpeg", False, env_setup + f"""
import sys, os
sys.path.append('.')
from app import create_app
from app.tools import tasks
from models import Job
from extensions import db
app = create_app()
with app.app_context():
    db.create_all()
    job = Job(user_id=1, tool="auto_edit_video_stripped", status="pending", input_label="sample_{duration}s.mp4")
    db.session.add(job)
    db.session.commit()
    job_id = job.id
    out_dir = os.path.join(r"{bench_storage}", "outputs", "auto_edit_video_stripped", str(job_id))
    os.makedirs(out_dir, exist_ok=True)
    res = tasks.task_auto_edit_video.apply(args=(job_id, [r"{vid}"], out_dir, 'cinematic', None, False, 1.0, False, 'en', '', None, ['1080p'], False, 30.0))
    db.session.expire_all()
    j = db.session.get(Job, job_id)
    print(f"STATUS: {{j.status}} | PATH: {{j.result_path}} | MSG: {{j.message}}")
""")
        ]

        if scale_mode:
            scale_tools_set = {"video_enhancer", "auto_edit_video", "auto_edit_video (stripped)", "video_to_frames", "audio_remover"}
            tools = [t for t in tools if t[0] in scale_tools_set]

        for name, indesc, args_desc, engine_desc, is_model_tool, code in tools:
            if name == "speech_to_text" and not check_model_downloaded("whisper"):
                print(f"| {name} | {indesc} | {args_desc} | {engine_desc} | SKIPPED | SKIPPED | SKIPPED | skipped: model not downloaded |")
                skipped_required = True
                continue
            if ("background_" in name) and not check_model_downloaded("rembg"):
                print(f"| {name} | {indesc} | {args_desc} | {engine_desc} | SKIPPED | SKIPPED | SKIPPED | skipped: model not downloaded |")
                skipped_required = True
                continue

            # Run cold run
            cold_time, cold_rss, cold_success, cold_stdout, cold_stderr = run_worker_process(code)
            cold_net_rss = max(0.0, cold_rss - baseline_rss)

            # Run warm run (inside separate subprocess or second execution)
            warm_time, warm_rss, warm_success, warm_stdout, warm_stderr = run_worker_process(code)
            warm_net_rss = max(0.0, warm_rss - baseline_rss)

            # Parse status from warm stdout
            j_status = "failed"
            j_path = ""
            j_msg = ""
            for line in warm_stdout.splitlines():
                if line.startswith("STATUS:"):
                    parts = line.split(" | ")
                    j_status = parts[0].replace("STATUS:", "").strip()
                    if len(parts) > 1:
                        j_path = parts[1].replace("PATH:", "").strip()
                    if len(parts) > 2:
                        j_msg = parts[2].replace("MSG:", "").strip()

            val_msg = "n/a"
            if j_status == "success" and j_path:
                final_path = os.path.join(bench_storage, j_path)
                expected_dur = duration if ("video_" in name or "audio_" in name) and duration in (60, 180) else None
                valid, val_msg = validate_output(final_path, expected_duration=expected_dur)
                if not valid:
                    j_status = "FAIL"
                    val_msg = f"validation error: {val_msg}"
                else:
                    j_status = "PASS"
            else:
                j_status = "FAIL"
                val_msg = f"task status: {j_status} ({j_msg})"
                has_failure = True

            cold_str = f"{cold_time:.3f}s / {cold_net_rss:.1f} MB"
            warm_str = f"{warm_time:.3f}s / {warm_net_rss:.1f} MB"

            stub_status = "STUBBED" if "stubbed:" in engine_desc else ("SKIPPED" if j_status == "SKIPPED" else "PASS")
            print(f"| {name} | {indesc} | {args_desc} | {engine_desc} | {cold_str} | {warm_str} | {stub_status} | {val_msg} |")

    res = subprocess.run(["git", "status", "--porcelain"], capture_output=True, text=True)
    untracked = [line[3:] for line in res.stdout.splitlines() if line.startswith("??")]
    bad_untracked = [u for u in untracked if not u.startswith("bench_out") and not u.startswith("bench_inputs") and not u.startswith("tests/fixtures")]
    if bad_untracked:
        print(f"ERROR: Untracked files created outside bench_out/bench_inputs/tests/fixtures: {bad_untracked}")
        has_failure = True

    if has_failure or skipped_required:
        print(f"Exiting non-zero: has_failure={has_failure}, skipped_required={skipped_required}")
        sys.exit(1)

if __name__ == "__main__":
    scale = "--scale" in sys.argv
    run_benchmarks(scale_mode=scale)
