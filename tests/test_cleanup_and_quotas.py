import os
import time
import pytest
from datetime import datetime, timedelta, timezone
from app import create_app
from extensions import db
from models import Job
from app.tools.tasks import cleanup_old_jobs

@pytest.fixture
def app(tmp_path):
    app = create_app()
    app.config.update({
        "TESTING": True,
        "WTF_CSRF_ENABLED": False,
        "STORAGE_ROOT": str(tmp_path / "storage"),
        "MAX_USER_STORAGE_MB": 1,
    })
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
        assert job.status == "failure"
        assert "cancelled" in job.message.lower()
