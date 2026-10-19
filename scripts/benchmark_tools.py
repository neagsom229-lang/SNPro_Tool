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
from reportlab.pdfgen import canvas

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
        c = canvas.Canvas(pdf_path, pagesize=letter)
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
    out_dir = os.path.abspath("bench_out").replace("\\", "/")
    img_dir = os.path.abspath("bench_inputs").replace("\\", "/")

    tools = [
        ("video_downloader", "https://www.youtube.com/watch?v=dQw4w9WgXcQ (stubbed: yt-dlp download)", False, f"""
import sys, os
sys.path.append('.')
from app import create_app
from app.tools import tasks
from models import Job
from extensions import db
import yt_dlp

original_download = yt_dlp.YoutubeDL.download
def mock_download(self, url_list):
    import shutil
    for out_opts in [self.params.get('outtmpl', '')]:
        dest = out_opts.replace("%(playlist_index|)s%(playlist_index& - |)s%(title)s.%(ext)s", "sample_video.mp4")
        os.makedirs(os.path.dirname(dest) if os.path.dirname(dest) else '.', exist_ok=True)
        shutil.copy(r"{vid}", dest if os.path.dirname(dest) else "sample_video.mp4")
    return 0
yt_dlp.YoutubeDL.download = mock_download

app = create_app()
with app.app_context():
    job = Job(user_id=1, tool="video_download", status="pending", input_label="youtube url")
    db.session.add(job)
    db.session.commit()
    job_id = job.id
    tasks.task_download_video.apply(args=(job_id, "https://www.youtube.com/watch?v=dQw4w9WgXcQ", "video", r"{out_dir}"))
"""),
        ("speech_to_text", "30s wav", True, f"""
import sys, os
sys.path.append('.')
from app import create_app
from app.tools import tasks
from models import Job
from extensions import db

app = create_app()
with app.app_context():
    job = Job(user_id=1, tool="speech_to_text", status="pending", input_label="sample_30s.wav")
    db.session.add(job)
    db.session.commit()
    job_id = job.id
    tasks.task_speech_to_text.apply(args=(job_id, r"{wav}", "en-US", r"{out_dir}"))
"""),
        ("video_to_frames", "15s 720p mp4", False, f"""
import sys, os
sys.path.append('.')
from app import create_app
from app.tools import tasks
from models import Job
from extensions import db
app = create_app()
with app.app_context():
    job = Job(user_id=1, tool="video_to_frames", status="pending", input_label="sample_15s.mp4")
    db.session.add(job)
    db.session.commit()
    job_id = job.id
    tasks.task_video_to_frames.apply(args=(job_id, r"{vid}", 1, r"{out_dir}"))
"""),
        ("pdf_to_word", "20-page pdf", False, f"""
import sys, os
sys.path.append('.')
from app import create_app
from app.tools import tasks
from models import Job
from extensions import db
app = create_app()
with app.app_context():
    job = Job(user_id=1, tool="pdf_to_word", status="pending", input_label="sample_20pages.pdf")
    db.session.add(job)
    db.session.commit()
    job_id = job.id
    tasks.task_pdf_to_word.apply(args=(job_id, r"{pdf}", r"{out_dir}"))
"""),
        ("images_to_video", "5 photos (1600px)", False, f"""
import sys, os
sys.path.append('.')
from app import create_app
from app.tools import tasks
from models import Job
from extensions import db
app = create_app()
with app.app_context():
    job = Job(user_id=1, tool="images_to_video", status="pending", input_label="5 photos")
    db.session.add(job)
    db.session.commit()
    job_id = job.id
    tasks.task_images_to_video.apply(args=(job_id, r"{img_dir}", 1, r"{wav}", r"{out_dir}"), kwargs={{'use_ken_burns': False, 'script': None, 'voice_id': None, 'voice_lang': 'en'}})
"""),
        ("qr_code", "20 bytes string", False, f"""
import sys, os
sys.path.append('.')
from app import create_app
from models import Job
from extensions import db
app = create_app()
with app.app_context():
    import qrcode
    job = Job(user_id=1, tool="qr_code", status="pending", input_label="qr text")
    db.session.add(job)
    db.session.commit()
    img = qrcode.make('https://example.com/snpro')
    img.save(r"{out_dir}/qr.png")
    job.status = "success"
    db.session.commit()
"""),
        ("text_to_speech", "50 words text", False, f"""
import sys, os
sys.path.append('.')
from app import create_app
from app.tools import tasks
from models import Job
from extensions import db
app = create_app()
with app.app_context():
    job = Job(user_id=1, tool="text_to_speech", status="pending", input_label="50 words")
    db.session.add(job)
    db.session.commit()
    job_id = job.id
    tasks.task_text_to_speech.apply(args=(job_id, 'Hello world benchmark speech synthesis engine running.', 'en', r"{out_dir}"))
"""),
        ("background_remover", "photo (1600px)", True, f"""
import sys, os
sys.path.append('.')
from app import create_app
from app.tools import tasks
from models import Job
from extensions import db
app = create_app()
with app.app_context():
    job = Job(user_id=1, tool="background_remover", status="pending", input_label="photo_1.jpg")
    db.session.add(job)
    db.session.commit()
    job_id = job.id
    tasks.task_remove_background.apply(args=(job_id, r"{imgs[0]}", r"{out_dir}"), kwargs={{'use_replicate': False}})
"""),
        ("background_replacer", "photo (1600px)", True, f"""
import sys, os
sys.path.append('.')
from app import create_app
from app.tools import tasks
from models import Job
from extensions import db
app = create_app()
with app.app_context():
    job = Job(user_id=1, tool="background_replacer", status="pending", input_label="photo_1.jpg")
    db.session.add(job)
    db.session.commit()
    job_id = job.id
    tasks.task_replace_background.apply(args=(job_id, r"{imgs[0]}", r"{imgs[1]}", "top", r"{out_dir}"), kwargs={{'use_replicate': False}})
"""),
        ("photo_repair", "photo (1600px)", True, f"""
import sys, os
sys.path.append('.')
from app import create_app
from app.tools import tasks
from models import Job
from extensions import db
app = create_app()
with app.app_context():
    job = Job(user_id=1, tool="photo_repair", status="pending", input_label="photo_1.jpg")
    db.session.add(job)
    db.session.commit()
    job_id = job.id
    tasks.task_repair_photo.apply(args=(job_id, r"{imgs[0]}", r"{out_dir}"), kwargs={{'ai_scale': 2, 'face_enhance': True}})
"""),
        ("audio_remover", "15s 720p mp4", False, f"""
import sys, os
sys.path.append('.')
from app import create_app
from app.tools import tasks
from models import Job
from extensions import db
app = create_app()
with app.app_context():
    job = Job(user_id=1, tool="audio_remover", status="pending", input_label="sample_15s.mp4")
    db.session.add(job)
    db.session.commit()
    job_id = job.id
    tasks.task_remove_audio.apply(args=(job_id, r"{vid}", "", r"{out_dir}"))
"""),
        ("video_enhancer", "15s 720p mp4", True, f"""
import sys, os
sys.path.append('.')
from app import create_app
from app.tools import tasks
from models import Job
from extensions import db
app = create_app()
with app.app_context():
    job = Job(user_id=1, tool="video_enhancer", status="pending", input_label="sample_15s.mp4")
    db.session.add(job)
    db.session.commit()
    job_id = job.id
    tasks.task_enhance_video.apply(args=(job_id,), kwargs={{'video_path': r"{vid}", 'out_dir': r"{out_dir}", 'target': '720p', 'denoise': True, 'sharpen': True, 'smooth_fps': False}})
"""),
        ("speech_translator", "30s wav", True, f"""
import sys, os, time
sys.path.append('.')
from app import create_app
from app.tools import tasks
from models import Job
from extensions import db
app = create_app()
with app.app_context():
    job = Job(user_id=1, tool="speech-translator", status="pending", input_label="sample_30s.wav")
    db.session.add(job)
    db.session.commit()
    job_id = job.id
print("[WORKER] Stage 1: Transcribe audio starting...")
t0 = time.time()
tasks.translate_speech_task.apply(args=(job_id, r"{wav}", "es"), kwargs={{'source_lang': 'en', 'elevenlabs_voice_id': None}})
print(f"[WORKER] Stage 1-4 completed in {{time.time() - t0:.2f}}s (transcribe, translate, TTS, mux)")
"""),
        ("combine_pdf", "20-page pdf", False, f"""
import sys, os
sys.path.append('.')
from app import create_app
from app.tools import tasks
from models import Job
from extensions import db
app = create_app()
with app.app_context():
    job = Job(user_id=1, tool="combine_pdf", status="pending", input_label="2 pdfs")
    db.session.add(job)
    db.session.commit()
    job_id = job.id
    tasks.task_combine_to_pdf.apply(args=(job_id, [r"{pdf}", r"{pdf}"], {{}}, r"{out_dir}"))
"""),
        ("video_speech_translator", "15s 720p mp4", True, f"""
import sys, os, time
sys.path.append('.')
from app import create_app
from app.tools import tasks
from models import Job
from extensions import db
app = create_app()
with app.app_context():
    job = Job(user_id=1, tool="video_speech_translator", status="pending", input_label="sample_15s.mp4")
    db.session.add(job)
    db.session.commit()
    job_id = job.id
print("[WORKER] Stage 1: Extract audio starting...")
t0 = time.time()
tasks.task_translate_video_speech.apply(args=(job_id, r"{vid}", "es", r"{out_dir}"), kwargs={{'source_lang': 'en', 'elevenlabs_voice_id': None, 'generate_subtitles': True}})
print(f"[WORKER] Stage 1-6 completed in {{time.time() - t0:.2f}}s (extract, transcribe, translate, TTS, mux, subtitles)")
"""),
        ("auto_edit_video", "15s 720p mp4", False, f"""
import sys, os
sys.path.append('.')
from app import create_app
from app.tools import tasks
from models import Job
from extensions import db
app = create_app()
with app.app_context():
    job = Job(user_id=1, tool="auto_edit_video", status="pending", input_label="sample_15s.mp4")
    db.session.add(job)
    db.session.commit()
    job_id = job.id
    tasks.task_auto_edit_video.apply(args=(job_id,), kwargs={{'clip_paths': [r"{vid}"], 'out_dir': r"{out_dir}", 'template_name': 'cinematic', 'custom_template_path': None, 'trim_silence_enabled': False, 'generate_captions': False, 'caption_language': 'en', 'title_text': '', 'music_path': None, 'output_formats': ['mp4'], 'auto_highlights': False, 'highlight_duration': 10}})
""")
    ]

    print("\n| tool | input size | seconds (cold / warm median) | peak RSS MB (cold / warm median) | status |")
    print("|---|---|---|---|---|")

    has_failure = False

    for name, indesc, is_model_tool, code in tools:
        runs = 2 if is_model_tool else 2
        times = []
        mems = []
        statuses = []
        worker_logs = []

        for run_idx in range(runs):
            elapsed, peak_rss, success, stdout, stderr = run_tool_subprocess(code)
            times.append(elapsed)
            mems.append(peak_rss)
            if success:
                statuses.append("success")
                if stdout:
                    worker_logs.append(stdout)
            else:
                err_msg = stderr.strip().splitlines()[-1] if stderr.strip() else "unknown error"
                if "TypeError" in stderr or "Error" in stderr:
                    print(f"ERROR FOR {name} (run {run_idx}):")
                    print(stderr)
                if "No API key" in err_msg or "Key" in err_msg or "402" in err_msg:
                    statuses.append("skipped: no key")
                else:
                    statuses.append(f"failed: {err_msg[:60]}")

        if is_model_tool and len(times) >= 2:
            cold_time, warm_time = times[0], statistics.median(times[1:])
            cold_mem, warm_mem = mems[0], statistics.median(mems[1:])
            time_str = f"{cold_time:.3f}s (cold) / {warm_time:.3f}s (warm)"
            mem_str = f"{cold_mem:.1f} MB (cold) / {warm_mem:.1f} MB (warm)"
        else:
            med_time = statistics.median(times)
            max_time = max(times)
            med_mem = statistics.median(mems)
            max_mem = max(mems)
            time_str = f"{med_time:.3f}s / {max_time:.3f}s"
            mem_str = f"{med_mem:.1f} MB / {max_mem:.1f} MB"

        final_status = "success"
        for st in statuses:
            if "failed" in st:
                final_status = st
                has_failure = True
                break
            elif "skipped" in st:
                final_status = st

        print(f"| {name} | {indesc} | {time_str} | {mem_str} | {final_status} |")
        if worker_logs:
            for log in worker_logs:
                for line in log.strip().splitlines():
                    print(f"  > {line}")

    if has_failure:
        sys.exit(1)

if __name__ == "__main__":
    run_benchmarks()
