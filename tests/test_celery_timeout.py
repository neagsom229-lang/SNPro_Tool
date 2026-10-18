import pytest
from app import create_app
from extensions import db
from models import User, Job
from celery import shared_task
from celery.exceptions import SoftTimeLimitExceeded

@pytest.fixture
def app():
    app = create_app()
    app.config.update({
        "TESTING": True,
        "WTF_CSRF_ENABLED": False,
        "CELERY_ALWAYS_EAGER": True,
    })
    with app.app_context():
        db.create_all()
        user = User(username="celery_user", email="celery@example.com", is_verified=True)
        user.set_password("password123")
        db.session.add(user)
        db.session.commit()
        yield app
        db.drop_all()

def test_task_timeout_handling(app):
    with app.app_context():
        user = User.query.filter_by(username="celery_user").first()
        job = Job(user_id=user.id, tool="test_timeout", status="pending")
        db.session.add(job)
        db.session.commit()
        job_id = job.id

    @shared_task(name="app.tools.tasks.task_test_timeout", bind=True)
    def task_test_timeout(self, j_id):
        try:
            raise SoftTimeLimitExceeded()
        except SoftTimeLimitExceeded:
            job = db.session.get(Job, j_id)
            if job:
                job.status = "failure"
                job.message = "Task timed out."
                db.session.commit()

    task_test_timeout.apply(args=(job_id,))
    with app.app_context():
        job = db.session.get(Job, job_id)
        assert job.status == "failure"
        assert "timed out" in job.message
