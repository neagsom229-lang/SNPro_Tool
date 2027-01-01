import os
import pytest
from tests.isolated_app import create_isolated_test_app
from extensions import db
from models import Job, User


@pytest.fixture
def app(tmp_path):
    flask_app, _db, _limiter, _ = create_isolated_test_app(tmp_path, name='phase76.db')
    flask_app.config.update({
        "STORAGE_ROOT": str(tmp_path / "storage"),
        "PER_USER_STORAGE_QUOTA_MB": 10,
    })
    os.makedirs(flask_app.config["STORAGE_ROOT"], exist_ok=True)
    with flask_app.app_context():
        db.create_all()
        u1 = User(username="user1", email="u1@example.com", is_verified=True)
        u1.set_password("password123")
        u2 = User(username="user2", email="u2@example.com", is_verified=True)
        u2.set_password("password123")
        db.session.add_all([u1, u2])
        db.session.commit()
        yield {"app": flask_app, "user1_id": u1.id, "user2_id": u2.id}
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app["app"].test_client()


def login_as(client, user_id):
    with client.session_transaction() as sess:
        sess["_user_id"] = str(user_id)
        sess["_fresh"] = True


def _make_running_job(flask_app, user_id, task_id="task-123"):
    with flask_app.app_context():
        job = Job(user_id=user_id, tool="test_long_ffmpeg_cancel", status="running", task_id=task_id)
        db.session.add(job)
        db.session.commit()
        out_dir = os.path.join(flask_app.config["STORAGE_ROOT"], "temp_cancel_test", str(job.id))
        os.makedirs(out_dir, exist_ok=True)
        out_file = os.path.join(out_dir, "out.mp4")
        with open(out_file, "wb") as f:
            f.write(b"fake")
        job.result_path = os.path.relpath(out_file, flask_app.config["STORAGE_ROOT"])
        db.session.commit()
        return job.id, out_dir, out_file


def test_cancel_endpoint_does_not_finalize_when_celery_reports_revoked(app, client, monkeypatch):
    """Phase 7.6.1 regression: REVOKED is not proof a running process exited."""
    flask_app = app["app"]
    user_id = app["user1_id"]
    job_id, out_dir, out_file = _make_running_job(flask_app, user_id)

    # Simulate Celery backend reporting REVOKED while process would still be alive.
    monkeypatch.setattr("app.tools.routes._celery_task_state", lambda task_id: "REVOKED")

    login_as(client, user_id)
    resp = client.post(f"/tools/job/{job_id}/cancel", follow_redirects=False)
    assert resp.status_code in (302, 303)

    with flask_app.app_context():
        job = db.session.get(Job, job_id)
        assert job.status == "cancelling"
        assert job.task_id == "task-123"  # must not be cleared before ack
        assert os.path.exists(out_dir)
        assert os.path.exists(out_file)


def test_cancel_endpoint_does_not_finalize_when_task_started(app, client, monkeypatch):
    flask_app = app["app"]
    user_id = app["user1_id"]
    job_id, out_dir, _ = _make_running_job(flask_app, user_id)
    monkeypatch.setattr("app.tools.routes._celery_task_state", lambda task_id: "STARTED")

    login_as(client, user_id)
    resp = client.post(f"/tools/job/{job_id}/cancel", follow_redirects=False)
    assert resp.status_code in (302, 303)

    with flask_app.app_context():
        job = db.session.get(Job, job_id)
        assert job.status == "cancelling"
        assert job.task_id == "task-123"
        assert os.path.exists(out_dir)


def test_cancel_endpoint_finalizes_only_after_terminal_worker_ack(app, client, monkeypatch):
    flask_app = app["app"]
    user_id = app["user1_id"]
    job_id, out_dir, out_file = _make_running_job(flask_app, user_id)
    # Worker finished (terminal). Process is no longer running.
    monkeypatch.setattr("app.tools.routes._celery_task_state", lambda task_id: "FAILURE")

    login_as(client, user_id)
    resp = client.post(f"/tools/job/{job_id}/cancel", follow_redirects=False)
    assert resp.status_code in (302, 303)

    with flask_app.app_context():
        job = db.session.get(Job, job_id)
        assert job.status == "cancelled"
        assert job.message == "Job cancelled by user."
        assert os.path.exists(out_dir) is False
        assert os.path.exists(out_file) is False


def test_cancel_endpoint_ownership_and_csrf(app):
    flask_app = app["app"]
    owner_id = app["user1_id"]
    other_id = app["user2_id"]
    job_id, out_dir, _ = _make_running_job(flask_app, owner_id)

    # ownership
    c = flask_app.test_client()
    login_as(c, other_id)
    resp = c.post(f"/tools/job/{job_id}/cancel")
    assert resp.status_code == 403
    with flask_app.app_context():
        job = db.session.get(Job, job_id)
        assert job.status == "running"

    # CSRF enforced when enabled
    flask_app.config["WTF_CSRF_ENABLED"] = True
    c2 = flask_app.test_client()
    login_as(c2, owner_id)
    resp = c2.post(f"/tools/job/{job_id}/cancel")
    assert resp.status_code == 400
    with flask_app.app_context():
        job = db.session.get(Job, job_id)
        assert job.status == "running"


def test_job_cancelled_status_is_treated_as_cancellation_signal(app):
    """Worker defensive check: cancelled status should also stop work."""
    from app.tools.tasks import _job_cancelled, CancelCheckState
    flask_app = app["app"]
    user_id = app["user1_id"]
    with flask_app.app_context():
        job = Job(user_id=user_id, tool="qr_code", status="cancelled", task_id="t1")
        db.session.add(job)
        db.session.commit()
        assert _job_cancelled(job.id) == CancelCheckState.CANCELLED
        job.status = "cancelling"
        db.session.commit()
        assert _job_cancelled(job.id) == CancelCheckState.CANCELLED
        job.status = "running"
        db.session.commit()
        assert _job_cancelled(job.id) == CancelCheckState.NOT_CANCELLED


def test_delete_does_not_finalize_when_revoked_but_not_stopped(app, client, monkeypatch):
    flask_app = app["app"]
    user_id = app["user1_id"]
    job_id, out_dir, out_file = _make_running_job(flask_app, user_id)
    monkeypatch.setattr("app.tools.routes._celery_task_state", lambda task_id: "REVOKED")

    login_as(client, user_id)
    resp = client.post(f"/tools/job/{job_id}/delete", follow_redirects=False)
    assert resp.status_code in (302, 303)

    with flask_app.app_context():
        job = db.session.get(Job, job_id)
        assert job is not None
        assert job.status == "cancelling"
        assert job.task_id == "task-123"
        assert os.path.exists(out_dir)
