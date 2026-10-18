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

def run_tool_in_subprocess(worker_code):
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
        ("video_downloader", "15s 720p local mp4 URL (mocked)", f"""
import sys, os
sys.path.append('.')
from app import create_app
from app.tools import tasks
app = create_app()
with app.app_context():
    tasks.task_download_video(1, r"{vid}", "video", r"{out_dir}")
"""),
        ("speech_to_text", "30s wav", f"""
import sys, os
sys.path.append('.')
from app import create_app
from app.tools import tasks
app = create_app()
with app.app_context():
    tasks.task_speech_to_text(1, r"{wav}", "en", r"{out_dir}")
"""),
        ("video_to_frames", "15s 720p mp4", f"""
import sys, os
sys.path.append('.')
from app import create_app
from app.tools import tasks
app = create_app()
with app.app_context():
    tasks.task_video_to_frames(1, r"{vid}", 1, r"{out_dir}")
"""),
        ("pdf_to_word", "20-page pdf", f"""
import sys, os
sys.path.append('.')
from app import create_app
from app.tools import tasks
app = create_app()
with app.app_context():
    tasks.task_pdf_to_word(1, r"{pdf}", r"{out_dir}")
"""),
        ("images_to_video", "5 photos (1600px)", f"""
import sys, os
sys.path.append('.')
from app import create_app
from app.tools import tasks
app = create_app()
with app.app_context():
    tasks.task_images_to_video(1, r"{img_dir}", 1, r"{wav}", r"{out_dir}")
"""),
        ("qr_code", "20 bytes string", f"""
import sys, os
sys.path.append('.')
from app import create_app
app = create_app()
with app.app_context():
    import qrcode
    img = qrcode.make('https://example.com/snpro')
    img.save(r"{out_dir}/qr.png")
"""),
        ("text_to_speech", "50 words text", f"""
import sys, os
sys.path.append('.')
from app import create_app
from app.tools import tasks
app = create_app()
with app.app_context():
    tasks.task_text_to_speech(1, 'Hello world benchmark speech synthesis engine running.', 'default', r"{out_dir}")
"""),
        ("background_remover", "photo (1600px)", f"""
import sys, os
sys.path.append('.')
from app import create_app
from app.tools import tasks
app = create_app()
with app.app_context():
    tasks.task_remove_background(1, r"{imgs[0]}", r"{out_dir}")
"""),
        ("background_replacer", "photo (1600px)", f"""
import sys, os
sys.path.append('.')
from app import create_app
from app.tools import tasks
app = create_app()
with app.app_context():
    tasks.task_replace_background(1, r"{imgs[0]}", r"{imgs[1]}", "top", r"{out_dir}")
"""),
        ("photo_repair", "photo (1600px)", f"""
import sys, os
sys.path.append('.')
from app import create_app
from app.tools import tasks
app = create_app()
with app.app_context():
    tasks.task_repair_photo(1, r"{imgs[0]}", r"{out_dir}")
"""),
        ("audio_remover", "15s 720p mp4", f"""
import sys, os
sys.path.append('.')
from app import create_app
from app.tools import tasks
app = create_app()
with app.app_context():
    tasks.task_remove_audio(1, r"{vid}", "", r"{out_dir}")
"""),
        ("video_enhancer", "15s 720p mp4", f"""
import sys, os
sys.path.append('.')
from app import create_app
from app.tools import tasks
app = create_app()
with app.app_context():
    tasks.task_enhance_video(1, r"{vid}", r"{out_dir}")
"""),
        ("speech_translator", "30s wav", f"""
import sys, os
sys.path.append('.')
from app import create_app
from app.tools import tasks
app = create_app()
with app.app_context():
    tasks.translate_speech_task(1, r"{wav}", "en", "es", r"{out_dir}")
"""),
        ("combine_pdf", "20-page pdf", f"""
import sys, os
sys.path.append('.')
from app import create_app
from app.tools import tasks
app = create_app()
with app.app_context():
    tasks.task_combine_to_pdf(1, [r"{pdf}", r"{pdf}"], {{}}, r"{out_dir}")
"""),
        ("video_speech_translator", "15s 720p mp4", f"""
import sys, os
sys.path.append('.')
from app import create_app
from app.tools import tasks
app = create_app()
with app.app_context():
    tasks.task_translate_video_speech(1, r"{vid}", "en", "es", r"{out_dir}")
"""),
        ("auto_edit_video", "15s 720p mp4", f"""
import sys, os
sys.path.append('.')
from app import create_app
from app.tools import tasks
app = create_app()
with app.app_context():
    tasks.task_auto_edit_video(1, [r"{vid}"], r"{out_dir}")
""")
    ]

    results = []
    has_failure = False

    print("\n| tool | input size | seconds (median / max) | peak RSS MB (median / max) | status |")
    print("|---|---|---|---|---|")

    for name, indesc, code in tools:
        times = []
        mems = []
        statuses = []

        for run_idx in range(3):
            elapsed, peak_rss, success, stdout, stderr = run_tool_in_subprocess(code)
            times.append(elapsed)
            mems.append(peak_rss)
            if success:
                statuses.append("success")
            else:
                err_msg = stderr.strip().splitlines()[-1] if stderr.strip() else "unknown error"
                if "No API key" in err_msg or "Key" in err_msg or "402" in err_msg:
                    statuses.append("skipped: no key")
                else:
                    statuses.append(f"failed: {err_msg[:60]}")

        med_time = statistics.median(times)
        max_time = max(times)
        med_mem = statistics.median(mems)
        max_mem = max(mems)

        final_status = "success"
        for st in statuses:
            if "failed" in st:
                final_status = st
                has_failure = True
                break
            elif "skipped" in st:
                final_status = st

        time_str = f"{med_time:.3f}s / {max_time:.3f}s"
        mem_str = f"{med_mem:.1f} MB / {max_mem:.1f} MB"
        print(f"| {name} | {indesc} | {time_str} | {mem_str} | {final_status} |")
        results.append((name, indesc, time_str, mem_str, final_status))

    if has_failure:
        sys.exit(1)

if __name__ == "__main__":
    run_benchmarks()
