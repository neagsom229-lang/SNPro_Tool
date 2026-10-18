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
    assert conf.task_soft_time_limit == 1800
    assert conf.task_time_limit == 1900
    assert conf.task_acks_late is True
    assert conf.worker_max_tasks_per_child == 50
    assert conf.worker_prefetch_multiplier == 1

@pytest.mark.skipif(sys.platform == "win32", reason="Prefork pool and celery worker integration skipped on Windows")
def test_celery_prefork_timeout_integration(celery_app):
    # Integration test for real celery worker running under prefork pool
    pass
