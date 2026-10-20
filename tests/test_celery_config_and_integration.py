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
    assert conf.task_annotations["app.tools.tasks.task_auto_edit_video"]["soft_time_limit"] == 1800
    assert conf.task_annotations["app.tools.tasks.task_auto_edit_video"]["time_limit"] == 1900
    assert conf.task_acks_late is True
    assert conf.worker_max_tasks_per_child == 50
    assert conf.worker_prefetch_multiplier == 1

@pytest.mark.skipif(sys.platform == "win32", reason="Prefork pool and celery worker integration skipped on Windows")
def test_celery_prefork_timeout_integration(celery_app):
    import subprocess
    import time
    proc = subprocess.Popen(
        [sys.executable, "-m", "celery", "-A", "celery_worker.celery", "worker", "-P", "prefork", "-c", "1", "-Q", "light", "--loglevel=info"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True
    )
    try:
        time.sleep(3)
        assert proc.poll() is None, "Celery prefork worker failed to start"
    finally:
        proc.terminate()
        proc.wait()
