import os
import sys
import pytest
from app import create_app
from extensions import make_celery
from tests.celery_broker_isolation import assert_isolated_celery_broker, require_isolated_test_broker_env

@pytest.fixture
def celery_app():
    # Use explicit isolated broker/backend when provided (required for real publish tests).
    broker = os.environ.get("SNPRO_TEST_CELERY_BROKER_URL", "").strip()
    backend = os.environ.get("SNPRO_TEST_CELERY_RESULT_BACKEND", "").strip()
    if broker and backend:
        os.environ["CELERY_BROKER_URL"] = broker
        os.environ["CELERY_RESULT_BACKEND"] = backend
        import config as config_module
        config_module.Config.CELERY_BROKER_URL = broker
        config_module.Config.CELERY_RESULT_BACKEND = backend
    app = create_app()
    app.config["TESTING"] = True
    if broker and backend:
        app.config["CELERY_BROKER_URL"] = broker
        app.config["CELERY_RESULT_BACKEND"] = backend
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
    import os
    from extensions import db
    from models import User, Job

    # Fail closed: require explicit isolated broker/backend before any task publication.
    try:
        broker_url, result_backend = require_isolated_test_broker_env()
    except RuntimeError as e:
        pytest.skip(str(e))
    assert_isolated_celery_broker(celery_app.conf.broker_url, celery_app.conf.result_backend,
                                   purpose="Prefork timeout integration (resolved celery.conf)")
    assert celery_app.conf.broker_url == broker_url
    assert celery_app.conf.result_backend == result_backend

    # task_test_prefork_timeout is only defined/registered when SNPRO_TEST_TASKS=1
    # at import time of app.tools._test_tasks. Set it for this in-process import;
    # the worker subprocess gets it separately via `env` below.
    os.environ["SNPRO_TEST_TASKS"] = "1"
    os.environ["CELERY_BROKER_URL"] = broker_url
    os.environ["CELERY_RESULT_BACKEND"] = result_backend
    sys.modules.pop("app.tools._test_tasks", None)
    from app.tools._test_tasks import task_test_prefork_timeout

    app = create_app()
    app.config["TESTING"] = True

    env = {**os.environ, "SNPRO_TEST_TASKS": "1", "CELERY_BROKER_URL": broker_url, "CELERY_RESULT_BACKEND": result_backend}
    proc = subprocess.Popen(
        [sys.executable, "-m", "celery", "-A", "celery_worker.celery", "worker", "-P", "prefork", "-c", "1", "-Q", "light", "-I", "app.tools._test_tasks", "--loglevel=info"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        env=env
    )
    try:
        worker_ready = False
        start_ping = time.time()
        while time.time() - start_ping < 30:
            try:
                pong = celery_app.control.ping(timeout=1)
                if pong:
                    worker_ready = True
                    break
            except Exception:
                pass
            if proc.poll() is not None:
                break
            time.sleep(0.5)

        if not worker_ready:
            stdout, stderr = proc.communicate(timeout=2)
            pytest.fail(f"Celery worker failed to start. Stdout:\n{stdout}\nStderr:\n{stderr}")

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

        stdout, stderr = proc.communicate(timeout=1) if proc.poll() is not None else ("", "")
        
        with app.app_context():
            job = db.session.get(Job, job_id)
            assert job.status == "failure", f"Job status should be 'failure', got '{job.status}'. Worker stdout:\n{stdout}\nStderr:\n{stderr}"
            assert "Task timed out" in job.message, f"Job message should contain 'Task timed out', got '{job.message}'. Worker stdout:\n{stdout}\nStderr:\n{stderr}"
            out_dir = os.path.join(app.config.get("STORAGE_ROOT", "storage"), "temp_test", str(job_id))
            assert not os.path.exists(out_dir), f"Temp directory {out_dir} should be cleaned up. Worker stdout:\n{stdout}\nStderr:\n{stderr}"

        assert res.state == "FAILURE", f"AsyncResult state should be 'FAILURE', got '{res.state}'. Worker stdout:\n{stdout}\nStderr:\n{stderr}"
        assert failed or res.failed(), f"Task exceeding soft time limit should fail under prefork worker within 20s. Worker stdout:\n{stdout}\nStderr:\n{stderr}"
    finally:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                proc.kill()

def test_routed_queues_consumed_by_workers(celery_app):
    conf = celery_app.conf
    routes = conf.task_routes or {}
    queues = {"light"} # default queue
    for task, route in routes.items():
        if isinstance(route, dict) and "queue" in route:
            queues.add(route["queue"])

    files_to_check = ["render.yaml", "Procfile", "supervisord.conf", "docs/QA.md"]
    for filepath in files_to_check:
        with open(filepath, "r", encoding="utf-8") as f:
            content = f.read()
        for q in queues:
            assert q in content, f"Queue '{q}' from task_routes not found in worker command/config of {filepath}"

