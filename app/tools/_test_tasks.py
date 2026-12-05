import os
import time
from flask import current_app
from celery import shared_task
from celery.exceptions import SoftTimeLimitExceeded
from extensions import db
from models import Job
from app.tools.tasks import handle_task_failure, run_job_command, TaskCancelledError

if os.environ.get("SNPRO_TEST_TASKS") == "1":
    @shared_task(name="app.tools.tasks.task_test_prefork_timeout", soft_time_limit=3, time_limit=6, bind=True)
    def task_test_prefork_timeout(self, job_id):
        job = db.session.get(Job, job_id)
        if job:
            job.status = "running"
            db.session.commit()
        out_dir = os.path.join(current_app.config.get("STORAGE_ROOT", "storage"), "temp_test", str(job_id))
        os.makedirs(out_dir, exist_ok=True)
        try:
            time.sleep(30)
        except SoftTimeLimitExceeded as e:
            handle_task_failure(job_id, "Task timed out", e, out_dir=out_dir)
            raise

    @shared_task(name="app.tools.tasks.task_test_long_ffmpeg_cancel", bind=True)
    def task_test_long_ffmpeg_cancel(self, job_id):
        job = db.session.get(Job, job_id)
        if job:
            job.status = "running"
            db.session.commit()
        out_dir = os.path.join(current_app.config.get("STORAGE_ROOT", "storage"), "temp_cancel_test", str(job_id))
        os.makedirs(out_dir, exist_ok=True)
        out_file = os.path.join(out_dir, "out.mp4")
        cmd = [
            "ffmpeg", "-y", "-re", "-f", "lavfi", "-i", "color=c=black:s=320x240:d=600",
            "-vf", "format=yuv420p", "-c:v", "libx264", "-preset", "ultrafast", out_file,
        ]
        try:
            import threading
            import app.tools.tasks as _tasks
            def _record_pid():
                for _ in range(120):
                    procs = list(_tasks._JOB_PROCS.get(int(job_id), set()))
                    if procs:
                        try:
                            pid = next(iter(procs)).pid
                            with open(os.path.join(out_dir, "ffmpeg.pid"), "w", encoding="utf-8") as f:
                                f.write(str(pid))
                            return
                        except Exception:
                            pass
                    time.sleep(0.1)
            threading.Thread(target=_record_pid, daemon=True).start()
            run_job_command(cmd, job_id=job_id, check=True, capture_output=True, text=True, cancel_poll_interval=0.2)
            job = db.session.get(Job, job_id)
            if job:
                job.status = "success"
                job.message = "Done"
                job.result_path = out_file
                db.session.commit()
        except TaskCancelledError as e:
            handle_task_failure(job_id, "Cancelled", e, out_dir=out_dir)
            raise
        except Exception as e:
            handle_task_failure(job_id, "FFmpeg failed", e, out_dir=out_dir)
            raise

    @shared_task(name="app.tools.tasks.task_test_quick_ok", bind=True)
    def task_test_quick_ok(self, job_id):
        job = db.session.get(Job, job_id)
        if job:
            job.status = "running"
            db.session.commit()
        job = db.session.get(Job, job_id)
        if job:
            job.status = "success"
            job.message = "quick ok"
            db.session.commit()
        return "ok"
