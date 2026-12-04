import os
import sys
import time
import subprocess
import pytest
from app import create_app
from extensions import db
from models import Job, User


@pytest.fixture
def app(tmp_path):
    flask_app = create_app()
    flask_app.config.update({
        "TESTING": True,
        "WTF_CSRF_ENABLED": False,
        "STORAGE_ROOT": str(tmp_path / "storage"),
        "PER_USER_STORAGE_QUOTA_MB": 10,
    })
    os.makedirs(flask_app.config["STORAGE_ROOT"], exist_ok=True)
    with flask_app.app_context():
        db.create_all()
        u1 = User(username="user1", email="u1@example.com", is_verified=True)
        u1.set_password("password123")
        db.session.add(u1)
        db.session.commit()
        yield {"app": flask_app, "user1_id": u1.id}
        db.drop_all()


@pytest.fixture
def client(app):
    return app["app"].test_client()


def login_as(client, user_id):
    with client.session_transaction() as sess:
        sess["_user_id"] = str(user_id)
        sess["_fresh"] = True


def test_no_programmatic_terminate_true_in_routes():
    """Phase 7.4: normal cancellation paths must not use revoke(terminate=True)."""
    import re
    routes_path = os.path.join(os.path.dirname(__file__), "..", "app", "tools", "routes.py")
    src = open(routes_path, encoding="utf-8").read()
    # Ignore comments; catch actual revoke(..., terminate=True)
    code_lines = []
    for line in src.splitlines():
        stripped = line.lstrip()
        if stripped.startswith("#"):
            continue
        code_lines.append(line.split("#", 1)[0])
    code = "\n".join(code_lines)
    assert not re.search(r"revoke\([^)]*terminate\s*=\s*True", code)


def test_run_job_command_cancels_and_kills_process(app):
    """Real subprocess: run_job_command must terminate the managed process on cancellation."""
    from app.tools.tasks import run_job_command, TaskCancelledError

    flask_app = app["app"]
    u1_id = app["user1_id"]
    with flask_app.app_context():
        job = Job(user_id=u1_id, tool="qr_code", status="running")
        db.session.add(job)
        db.session.commit()
        job_id = job.id

        cmd = [sys.executable, "-c", "import time; time.sleep(60)"]
        # Mark job cancelling in another thread after a short delay
        import threading

        def mark_cancel():
            time.sleep(0.5)
            with flask_app.app_context():
                j = db.session.get(Job, job_id)
                j.status = "cancelling"
                db.session.commit()

        t = threading.Thread(target=mark_cancel, daemon=True)
        t.start()

        start = time.time()
        with pytest.raises(TaskCancelledError):
            run_job_command(cmd, job_id=job_id, check=True, capture_output=True, text=True, cancel_poll_interval=0.2)
        elapsed = time.time() - start
        t.join(timeout=5)
        assert elapsed < 15, f"Cancellation took too long: {elapsed}s"


def test_run_job_command_success(app):
    from app.tools.tasks import run_job_command

    flask_app = app["app"]
    with flask_app.app_context():
        job = Job(user_id=app["user1_id"], tool="qr_code", status="running")
        db.session.add(job)
        db.session.commit()
        res = run_job_command([sys.executable, "-c", "print('ok')"], job_id=job.id, check=True, capture_output=True, text=True)
        assert "ok" in (res.stdout or "")


def test_maybe_finalize_cancel_uses_revoke_without_terminate(app, monkeypatch):
    from app.tools import routes as routes_mod

    flask_app = app["app"]
    u1_id = app["user1_id"]
    calls = []

    class FakeControl:
        def revoke(self, task_id, terminate=False, **kwargs):
            calls.append({"task_id": task_id, "terminate": terminate})

    class FakeCelery:
        control = FakeControl()

    monkeypatch.setattr("extensions.celery", FakeCelery(), raising=False)

    with flask_app.app_context():
        job = Job(user_id=u1_id, tool="qr_code", status="cancelling", task_id="task-123")
        db.session.add(job)
        db.session.commit()
        # Task still running -> cooperative cancel should not finalize.
        monkeypatch.setattr(routes_mod, "_celery_task_state", lambda tid: "STARTED")
        finalized = routes_mod._maybe_finalize_cancel(job)
        assert finalized is False
        assert calls
        assert all(c["terminate"] is False for c in calls)
        # Once stopped, finalize should succeed.
        monkeypatch.setattr(routes_mod, "_celery_task_state", lambda tid: "SUCCESS")
        finalized = routes_mod._maybe_finalize_cancel(job)
        assert finalized is True


def test_job_delete_does_not_delete_while_task_running(app, client, monkeypatch):
    from app.tools import routes as routes_mod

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
        job = Job(user_id=u1_id, tool="qr_code", status="running", task_id="task-xyz",
                  result_path=os.path.relpath(res_file, storage_root))
        db.session.add(job)
        db.session.commit()
        job_id = job.id

    # Task still STARTED - should not delete files
    monkeypatch.setattr(routes_mod, "_celery_task_state", lambda tid: "STARTED")
    res = client.post(f"/tools/job/{job_id}/delete", follow_redirects=True)
    assert res.status_code == 200
    assert os.path.exists(res_file)
    with flask_app.app_context():
        db.session.expire_all()
        job = db.session.get(Job, job_id)
        assert job is not None
        assert job.status == "cancelling"
