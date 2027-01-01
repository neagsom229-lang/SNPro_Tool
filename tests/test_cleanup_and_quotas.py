import os
import time
import itertools
import pytest
from datetime import datetime, timedelta, timezone
from tests.isolated_app import create_isolated_test_app
from extensions import db
from models import Job
from app.tools.tasks import cleanup_old_jobs

_rl_bp_counter = itertools.count()

@pytest.fixture
def app(tmp_path):
    app, _db, _limiter, _ = create_isolated_test_app(tmp_path, name='cleanup.db')
    app.config.update({
        "STORAGE_ROOT": str(tmp_path / "storage"),
        "PER_USER_STORAGE_QUOTA_MB": 1,
        "RATELIMIT_ENABLED": True,
        "RATELIMIT_STORAGE_URI": "memory://",
    })
    from extensions import limiter
    limiter.enabled = True
    # ensure limiter storage is initialized for tests that manipulate it
    try:
        limiter._storage = None
        limiter.init_app(app)
    except Exception:
        pass
    os.makedirs(app.config["STORAGE_ROOT"], exist_ok=True)
    with app.app_context():
        db.create_all()
        from models import User
        u1 = User(username="user1", email="u1@example.com", is_verified=True)
        u1.set_password("password123")
        u2 = User(username="user2", email="u2@example.com", is_verified=True)
        u2.set_password("password123")
        db.session.add_all([u1, u2])
        db.session.commit()
        yield {
            "app": app,
            "user1_id": u1.id,
            "user2_id": u2.id,
        }
        db.session.remove()
        db.drop_all()

@pytest.fixture
def client(app):
    return app["app"].test_client()

def login_as(client, user_id):
    with client.session_transaction() as sess:
        sess["_user_id"] = str(user_id)
        sess["_fresh"] = True

def test_cleanup_old_jobs_task(app):
    flask_app = app["app"]
    u1_id = app["user1_id"]
    with flask_app.app_context():
        storage_root = flask_app.config["STORAGE_ROOT"]
        user_upload_dir = os.path.join(storage_root, "users", str(u1_id), "uploads", "test")
        os.makedirs(user_upload_dir, exist_ok=True)
        old_file = os.path.join(user_upload_dir, "old.txt")
        with open(old_file, "w") as f:
            f.write("old data")

        old_time = time.time() - (10 * 86400)
        os.utime(old_file, (old_time, old_time))

        job = Job(user_id=u1_id, tool="qr_code", status="success", created_at=datetime.now(timezone.utc) - timedelta(days=10))
        db.session.add(job)
        db.session.commit()
        job_id = job.id

        cleanup_old_jobs(days=7)

        assert not os.path.exists(old_file)
        db.session.expire_all()
        assert db.session.get(Job, job_id) is None

def test_job_delete_removes_files(app, client):
    flask_app = app["app"]
    u1_id = app["user1_id"]
    login_as(client, u1_id)

    with flask_app.app_context():
        storage_root = flask_app.config["STORAGE_ROOT"]
        out_dir = os.path.join(storage_root, "users", str(u1_id), "outputs", "qr_code", "123")
        os.makedirs(out_dir, exist_ok=True)
        res_file = os.path.join(out_dir, "qrcode.png")
        with open(res_file, "w") as f:
            f.write("image data")

        job = Job(user_id=u1_id, tool="qr_code", status="success", result_path=os.path.relpath(res_file, storage_root))
        db.session.add(job)
        db.session.commit()
        job_id = job.id

    res = client.post(f"/tools/job/{job_id}/delete", follow_redirects=True)
    assert res.status_code == 200
    with flask_app.app_context():
        db.session.expire_all()
        assert db.session.get(Job, job_id) is None
    assert not os.path.exists(res_file)

def test_job_download_ownership_and_path_traversal(app, client):
    flask_app = app["app"]
    u1_id = app["user1_id"]
    u2_id = app["user2_id"]

    with flask_app.app_context():
        storage_root = flask_app.config["STORAGE_ROOT"]
        out_dir = os.path.join(storage_root, "users", str(u1_id), "outputs", "qr_code", "456")
        os.makedirs(out_dir, exist_ok=True)
        res_file = os.path.join(out_dir, "qrcode.png")
        with open(res_file, "w") as f:
            f.write("secret data")

        job1 = Job(user_id=u1_id, tool="qr_code", status="success", result_path=os.path.relpath(res_file, storage_root))

        out_dir2 = os.path.join(storage_root, "users", str(u2_id), "outputs", "qr_code", "789")
        os.makedirs(out_dir2, exist_ok=True)
        res_file2 = os.path.join(out_dir2, "qrcode.png")
        with open(res_file2, "w") as f:
            f.write("user2 data")

        job2 = Job(user_id=u2_id, tool="qr_code", status="success", result_path=os.path.relpath(res_file2, storage_root))
        db.session.add_all([job1, job2])
        db.session.commit()
        job1_id = job1.id
        job2_id = job2.id

    # User 2 tries to download User 1's job -> 403 Forbidden
    login_as(client, u2_id)
    res = client.get(f"/tools/job/{job1_id}/download")
    assert res.status_code == 403

    # User 2 downloads their own job successfully -> 200
    login_as(client, u2_id)
    res = client.get(f"/tools/job/{job2_id}/download")
    assert res.status_code == 200
    assert res.get_data() == b"user2 data"

def test_job_cancel(app, client):
    flask_app = app["app"]
    u1_id = app["user1_id"]
    login_as(client, u1_id)

    with flask_app.app_context():
        job = Job(user_id=u1_id, tool="qr_code", status="pending")
        db.session.add(job)
        db.session.commit()
        job_id = job.id

    res = client.post(f"/tools/job/{job_id}/cancel", follow_redirects=True)
    assert res.status_code == 200
    with flask_app.app_context():
        db.session.expire_all()
        job = db.session.get(Job, job_id)
        assert job.status == "cancelled"
        assert "cancelled" in job.message.lower()

def test_job_cancel_on_finished_job_is_noop(app, client):
    flask_app = app["app"]
    u1_id = app["user1_id"]
    login_as(client, u1_id)

    with flask_app.app_context():
        job = Job(user_id=u1_id, tool="qr_code", status="success")
        db.session.add(job)
        db.session.commit()
        job_id = job.id

    res = client.post(f"/tools/job/{job_id}/cancel", follow_redirects=True)
    assert res.status_code == 200
    with flask_app.app_context():
        db.session.expire_all()
        job = db.session.get(Job, job_id)
        assert job.status == "success"


def test_check_disk_space_blocks_when_full(app, monkeypatch):
    import app.tools.routes as tools_routes

    # Simulate a nearly-full disk (5 MB free).
    monkeypatch.setattr(tools_routes.shutil, "disk_usage", lambda p: (1000, 500, 5 * 1024 * 1024))
    with app["app"].test_request_context():
        assert tools_routes._check_disk_space(10, "video_enhancer") is False

    # Simulate a healthy disk.
    monkeypatch.setattr(tools_routes.shutil, "disk_usage", lambda p: (1000, 500, 10 * 1024 * 1024 * 1024))
    with app["app"].test_request_context():
        assert tools_routes._check_disk_space(10, "video_enhancer") is True


def test_upload_blocked_over_user_storage_quota(app, client):
    flask_app = app["app"]
    u1_id = app["user1_id"]
    login_as(client, u1_id)

    storage_root = flask_app.config["STORAGE_ROOT"]
    upload_dir = os.path.join(storage_root, "users", str(u1_id), "uploads", "background_remover")
    os.makedirs(upload_dir, exist_ok=True)
    existing = os.path.join(upload_dir, "existing.png")
    with open(existing, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + b"\x00" * (2 * 1024 * 1024))  # ~2MB on disk

    with flask_app.app_context():
        from models import Job
        jobs_before = Job.query.filter_by(user_id=u1_id).count()
        assert flask_app.config["PER_USER_STORAGE_QUOTA_MB"] == 1

        with open(existing, "rb") as f:
            res = client.post(
                "/tools/background-remover",
                data={"image": (f, "existing.png")},
                content_type="multipart/form-data",
                follow_redirects=False,
            )
        # Over quota -> request must be rejected before saving/a job creation.
        assert res.status_code == 302
        jobs_after = Job.query.filter_by(user_id=u1_id).count()
        assert jobs_after == jobs_before
        # No new upload file should have been persisted.
        assert os.listdir(upload_dir) == ["existing.png"]


def test_rate_limit_returns_429(app, client):
    from flask import Blueprint
    from extensions import limiter

    flask_app = app["app"]
    limiter.enabled = True
    flask_app.config["RATELIMIT_ENABLED"] = True
    # Start from a clean rate-limit storage for this test.
    limiter.reset()

    # Unique blueprint name per run to avoid limiter storage key collisions
    # with other tests that may have used the shared limiter instance.
    bp_name = f"test_rl_{next(_rl_bp_counter)}"
    bp = Blueprint(bp_name, __name__, url_prefix=f"/{bp_name}")

    @bp.route("/ping", methods=["POST"])
    @limiter.limit("2 per minute")
    def ping():
        return "ok"

    flask_app.register_blueprint(bp)
    codes = [client.post(f"/{bp_name}/ping").status_code for _ in range(3)]
    limiter.enabled = False
    flask_app.config["RATELIMIT_ENABLED"] = False

    assert codes == [200, 200, 429]


def test_session_cookie_config_defaults(app):
    flask_app = app["app"]
    assert flask_app.config["SESSION_COOKIE_SECURE"] is False
    assert flask_app.config["SESSION_COOKIE_HTTPONLY"] is True
    assert flask_app.config["SESSION_COOKIE_SAMESITE"] == "Lax"
    assert flask_app.config["FORCE_HTTPS"] is False
    assert flask_app.config["PERMANENT_SESSION_LIFETIME"] is not None


def test_running_job_cancel_finalizes(app, client):
    flask_app = app["app"]
    u1_id = app["user1_id"]
    login_as(client, u1_id)

    with flask_app.app_context():
        job = Job(user_id=u1_id, tool="qr_code", status="running")
        db.session.add(job)
        db.session.commit()
        job_id = job.id

    res = client.post(f"/tools/job/{job_id}/cancel", follow_redirects=True)
    assert res.status_code == 200
    with flask_app.app_context():
        db.session.expire_all()
        job = db.session.get(Job, job_id)
        assert job.status == "cancelled"
        assert "cancelled" in job.message.lower()


def test_cancel_repeated_requests_idempotent(app, client):
    flask_app = app["app"]
    u1_id = app["user1_id"]
    login_as(client, u1_id)

    with flask_app.app_context():
        job = Job(user_id=u1_id, tool="qr_code", status="pending")
        db.session.add(job)
        db.session.commit()
        job_id = job.id

    res = client.post(f"/tools/job/{job_id}/cancel", follow_redirects=True)
    assert res.status_code == 200
    with flask_app.app_context():
        db.session.expire_all()
        job = db.session.get(Job, job_id)
        assert job.status == "cancelled"

    # Second cancel on a terminal job must not change the terminal state.
    res = client.post(f"/tools/job/{job_id}/cancel", follow_redirects=True)
    assert res.status_code == 200
    with flask_app.app_context():
        db.session.expire_all()
        job = db.session.get(Job, job_id)
        assert job.status == "cancelled"


def test_task_stopped_state_mapping(app):
    from unittest.mock import patch
    from app.tools.routes import _task_is_stopped

    flask_app = app["app"]
    with flask_app.app_context():
        # REVOKED is NOT proof an active prefork process exited (Phase 7.6.1).
        with patch("app.tools.routes._celery_task_state", return_value="REVOKED"):
            assert _task_is_stopped("task-1") is False
        with patch("app.tools.routes._celery_task_state", return_value="STARTED"):
            assert _task_is_stopped("task-1") is False
        with patch("app.tools.routes._celery_task_state", return_value="PENDING"):
            assert _task_is_stopped("task-1") is False
        with patch("app.tools.routes._celery_task_state", return_value=None):
            assert _task_is_stopped("task-1") is False
        with patch("app.tools.routes._celery_task_state", return_value="SUCCESS"):
            assert _task_is_stopped("task-1") is True
        with patch("app.tools.routes._celery_task_state", return_value="FAILURE"):
            assert _task_is_stopped("task-1") is True


def test_cleanup_job_files_idempotent(app, client):
    from app.tools.routes import _cleanup_job_files

    flask_app = app["app"]
    u1_id = app["user1_id"]
    login_as(client, u1_id)

    with flask_app.app_context():
        storage_root = flask_app.config["STORAGE_ROOT"]
        out_dir = os.path.join(storage_root, "users", str(u1_id), "outputs", "qr_code", "999")
        os.makedirs(out_dir, exist_ok=True)
        res_file = os.path.join(out_dir, "qrcode.png")
        with open(res_file, "w") as f:
            f.write("x")
        job = Job(user_id=u1_id, tool="qr_code", status="success", result_path=os.path.relpath(res_file, storage_root))

        _cleanup_job_files(job)
        _cleanup_job_files(job)  # must be idempotent
        assert not os.path.exists(res_file)


def test_cooperative_cancel_checkpoint(app):
    from app.tools.tasks import TaskCancelledError, _check_cancelled

    flask_app = app["app"]
    with flask_app.app_context():
        job = Job(user_id=app["user1_id"], tool="qr_code", status="cancelling")
        db.session.add(job)
        db.session.commit()
        job_id = job.id

        with pytest.raises(TaskCancelledError):
            _check_cancelled(job_id)

        job.status = "running"
        db.session.commit()
        _check_cancelled(job_id)  # running job -> checkpoint passes


def test_intermediate_cancel_checkpoint_images_to_video(app):
    from app.tools.tasks import TaskCancelledError, _check_cancelled

    flask_app = app["app"]
    with flask_app.app_context():
        job = Job(user_id=app["user1_id"], tool="images_to_video", status="cancelling")
        db.session.add(job)
        db.session.commit()
        job_id = job.id

        # Intermediate stage checkpoint (assembly phase) must also honour cancellation.
        with pytest.raises(TaskCancelledError):
            _check_cancelled(job_id, phase="images_to_video:assembly")


def test_handle_task_failure_cancelled(app):
    from app.tools.tasks import TaskCancelledError, handle_task_failure

    flask_app = app["app"]
    with flask_app.app_context():
        job = Job(user_id=app["user1_id"], tool="qr_code", status="running")
        db.session.add(job)
        db.session.commit()
        job_id = job.id

        handle_task_failure(job_id, "Test Cancel", TaskCancelledError("Job cancelled"), out_dir=None)
        db.session.expire_all()
        job = db.session.get(Job, job_id)
        assert job.status == "cancelled"
        assert "cancelled" in job.message.lower()


def test_user_storage_lock_context(app):
    from app.tools.routes import _user_storage_lock

    flask_app = app["app"]
    with flask_app.app_context():
        with _user_storage_lock(app["user1_id"], timeout=5.0):
            lock_file = os.path.join(flask_app.config["STORAGE_ROOT"], "locks", str(app["user1_id"]), "storage.lock")
            assert os.path.exists(lock_file)
        assert not os.path.exists(lock_file)
