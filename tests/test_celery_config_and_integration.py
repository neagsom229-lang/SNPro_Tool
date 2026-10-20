import sys
import pytest
from app import create_app
from extensions import make_celery

@pytest.fixture
def celery_app():
    app = create_app()
    app.config["TESTING"] = True
    celery = make_celery(app)
    return celery

def test_celery_configuration_limits(celery_app):
    conf = celery_app.conf
    assert conf.task_soft_time_limit == 600
    assert conf.task_time_limit == 660
    annotations = conf.task_annotations
    for task_name in [
        "app.tools.tasks.task_download_video",
        "app.tools.tasks.task_speech_to_text",
        "app.tools.tasks.task_video_to_frames",
        "app.tools.tasks.task_pdf_to_word",
        "app.tools.tasks.task_images_to_video",
        "app.tools.tasks.task_remove_background",
        "app.tools.tasks.task_remove_background_batch",
        "app.tools.tasks.task_replace_background",
        "app.tools.tasks.task_repair_photo",
        "app.tools.tasks.task_remove_audio",
        "app.tools.tasks.task_enhance_video",
        "app.tools.tasks.translate_speech_task",
        "app.tools.tasks.task_combine_to_pdf",
        "app.tools.tasks.task_translate_video_speech",
        "app.tools.tasks.task_auto_edit_video",
        "tools.cleanup_old_jobs",
        "tools.watchdog_stuck_jobs",
    ]:
        assert task_name in annotations

    assert annotations["app.tools.tasks.task_auto_edit_video"]["soft_time_limit"] == 1800
    assert annotations["app.tools.tasks.task_auto_edit_video"]["time_limit"] == 1900
    assert conf.task_acks_late is True
    assert conf.worker_max_tasks_per_child == 50
    assert conf.worker_prefetch_multiplier == 1

@pytest.mark.skipif(sys.platform == "win32", reason="Prefork pool and celery worker integration skipped on Windows")
def test_celery_prefork_timeout_integration(celery_app):
    import subprocess
    import time
    from celery import shared_task
    from extensions import db
    from models import User, Job

    app = create_app()
    app.config["TESTING"] = True
    
    @shared_task(name="app.tools.tasks.task_test_prefork_timeout", soft_time_limit=3, time_limit=6)
    def task_test_prefork_timeout(job_id):
        time.sleep(30)
        return "done"

    proc = subprocess.Popen(
        [sys.executable, "-m", "celery", "-A", "celery_worker.celery", "worker", "-P", "prefork", "-c", "1", "-Q", "light", "--loglevel=info"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True
    )
    try:
        time.sleep(4) # allow worker to start
        with app.app_context():
            user = User.query.first()
            if not user:
                user = User(username="prefork_user", email="prefork@example.com", is_verified=True)
                user.set_password("password123")
                db.session.add(user)
                db.session.commit()
            job = Job(user_id=user.id, tool="test_prefork_timeout", status="pending")
            db.session.add(job)
            db.session.commit()
            job_id = job.id

        res = task_test_prefork_timeout.apply_async(args=(job_id,), queue="light")
        
        start_t = time.time()
        failed = False
        while time.time() - start_t < 20:
            try:
                res.get(timeout=1)
            except Exception:
                if res.status in ("FAILURE", "REVOKED") or res.failed():
                    failed = True
                    break
            time.sleep(1)
        assert failed or res.failed(), "Task exceeding soft time limit should fail under prefork worker within 20s"
    finally:
        proc.terminate()
        proc.wait()
