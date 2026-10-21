import pytest
import os
from flask import current_app
from app import create_app
from extensions import db
from models import User, Job
from celery import shared_task
from celery.exceptions import SoftTimeLimitExceeded
from app.tools.tasks import (
    task_download_video, task_speech_to_text, task_text_to_speech,
    translate_speech_task, task_video_to_frames, task_pdf_to_word,
    task_images_to_video, task_remove_background, task_remove_background_batch,
    task_replace_background, task_repair_photo, task_remove_audio,
    task_enhance_video, task_combine_to_pdf, task_translate_video_speech,
    task_auto_edit_video, handle_task_failure
)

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
        user = User(username="celery_timeout_user", email="timeout@example.com", is_verified=True)
        user.set_password("password123")
        db.session.add(user)
        db.session.commit()
        yield app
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
