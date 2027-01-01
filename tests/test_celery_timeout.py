import pytest
import os
from flask import current_app
from tests.isolated_app import create_isolated_test_app
from extensions import db
from models import User, Job
from celery import shared_task
from celery.exceptions import SoftTimeLimitExceeded
from app.tools.tasks import (
    handle_task_failure
)

@pytest.fixture
def app(tmp_path):
    app, _db, _limiter, _ = create_isolated_test_app(tmp_path, name='celery_timeout.db')
    app.config.update({
        "CELERY_ALWAYS_EAGER": True,
    })
    with app.app_context():
        db.create_all()
        user = User(username="celery_timeout_user", email="timeout@example.com", is_verified=True)
        user.set_password("password123")
        db.session.add(user)
        db.session.commit()
        yield app
        db.session.remove()
        db.drop_all()

def test_task_timeout_handling(app):
    with app.app_context():
        user = User.query.filter_by(username="celery_timeout_user").first()
        job = Job(user_id=user.id, tool="test_timeout", status="pending")
        db.session.add(job)
        db.session.commit()
        job_id = job.id

    @shared_task(name="app.tools.tasks.task_test_timeout", bind=True)
    def task_test_timeout(self, j_id):
        try:
            raise SoftTimeLimitExceeded()
        except SoftTimeLimitExceeded as e:
            out_dir = os.path.join(current_app.config.get("STORAGE_ROOT", "storage"), "temp_test", str(j_id))
            os.makedirs(out_dir, exist_ok=True)
            handle_task_failure(j_id, "This job took too long and was stopped", e, out_dir=out_dir)

    task_test_timeout.apply(args=(job_id,))
    with app.app_context():
        job = db.session.get(Job, job_id)
        assert job.status == "failure"
        assert "This job took too long and was stopped" in job.message
        out_dir = os.path.join(app.config.get("STORAGE_ROOT", "storage"), "temp_test", str(job_id))
        assert not os.path.exists(out_dir)
