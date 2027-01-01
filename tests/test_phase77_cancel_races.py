import os
import sys
import time
import threading

import pytest

from tests.isolated_app import create_isolated_test_app
from extensions import db
from models import Job, User


@pytest.fixture
def app(tmp_path):
    flask_app, _db, _limiter, _ = create_isolated_test_app(tmp_path, name='phase77.db')
    flask_app.config.update({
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


def test_repeated_cancel_requests_are_safe(app, client, monkeypatch):
    """A: repeated cancellation while task not stopped is idempotent and non-destructive."""
    flask_app = app["app"]
    user_id = app["user1_id"]
    job_id, out_dir, out_file = _make_running_job(flask_app, user_id)
    monkeypatch.setattr("app.tools.routes._celery_task_state", lambda task_id: "STARTED")

    login_as(client, user_id)
    for _ in range(3):
        resp = client.post(f"/tools/job/{job_id}/cancel", follow_redirects=False)
        assert resp.status_code in (302, 303)
        with flask_app.app_context():
            job = db.session.get(Job, job_id)
            assert job.status == "cancelling"
            assert job.task_id == "task-123"
            assert os.path.exists(out_dir)
            assert os.path.exists(out_file)


def test_repeated_cancel_after_terminal_ack_finalizes_once(app, client, monkeypatch):
    """A: once terminally acknowledged, repeated cancel/finalize is safe."""
    flask_app = app["app"]
    user_id = app["user1_id"]
    job_id, out_dir, out_file = _make_running_job(flask_app, user_id)
    monkeypatch.setattr("app.tools.routes._celery_task_state", lambda task_id: "SUCCESS")

    login_as(client, user_id)
    for _ in range(2):
        resp = client.post(f"/tools/job/{job_id}/cancel", follow_redirects=False)
        assert resp.status_code in (302, 303)

    with flask_app.app_context():
        job = db.session.get(Job, job_id)
        assert job.status == "cancelled"
        assert job.message == "Job cancelled by user."
    assert not os.path.exists(out_dir)
    assert not os.path.exists(out_file)


def test_cancel_near_completion_terminal_ack_wins_cleanly(app, client, monkeypatch):
    """B: if worker already terminally acknowledged, cancel request finalizes cleanly (no stuck cancelling)."""
    flask_app = app["app"]
    user_id = app["user1_id"]
    job_id, out_dir, out_file = _make_running_job(flask_app, user_id)
    # Simulate near-completion: task reached terminal state before/at cancel handling.
    monkeypatch.setattr("app.tools.routes._celery_task_state", lambda task_id: "FAILURE")

    login_as(client, user_id)
    resp = client.post(f"/tools/job/{job_id}/cancel", follow_redirects=False)
    assert resp.status_code in (302, 303)
    with flask_app.app_context():
        job = db.session.get(Job, job_id)
        assert job.status == "cancelled"
        assert job.message == "Job cancelled by user."
    assert not os.path.exists(out_dir)
    assert not os.path.exists(out_file)


def test_run_job_command_normal_completion_not_cancelled(app):
    """B: normal process completion returns result and does not raise cancellation."""
    from app.tools.tasks import run_job_command

    flask_app = app["app"]
    with flask_app.app_context():
        job = Job(user_id=app["user1_id"], tool="qr_code", status="running")
        db.session.add(job)
        db.session.commit()
        res = run_job_command(
            [sys.executable, "-c", "print('done')"],
            job_id=job.id,
            check=True,
            capture_output=True,
            text=True,
            cancel_poll_interval=0.1,
        )
        assert res.returncode == 0
        assert "done" in (res.stdout or "")


def test_process_exit_during_cancel_is_reaped(app):
    """C: process exits while cancellation is being handled; no hang, job marked cancelled by caller."""
    from app.tools.tasks import run_job_command, TaskCancelledError

    flask_app = app["app"]
    with flask_app.app_context():
        job = Job(user_id=app["user1_id"], tool="qr_code", status="running")
        db.session.add(job)
        db.session.commit()
        job_id = job.id

        cmd = [sys.executable, "-c", "import time; time.sleep(30)"]

        def mark_cancel():
            time.sleep(0.3)
            with flask_app.app_context():
                j = db.session.get(Job, job_id)
                j.status = "cancelling"
                db.session.commit()

        t = threading.Thread(target=mark_cancel, daemon=True)
        t.start()
        start = time.time()
        with pytest.raises(TaskCancelledError):
            run_job_command(cmd, job_id=job_id, check=True, capture_output=True, text=True, cancel_poll_interval=0.1)
        elapsed = time.time() - start
        t.join(timeout=5)
        assert elapsed < 15
        from app.tools.tasks import _JOB_PROCS, _JOB_PROCS_LOCK
        with _JOB_PROCS_LOCK:
            assert job_id not in _JOB_PROCS


def test_delayed_pipe_eof_dead_process_does_not_hang(app, caplog):
    """D: dead process with delayed pipe EOF must not hang communicate() in cancel path."""
    from app.tools.tasks import run_job_command, TaskCancelledError

    flask_app = app["app"]
    with flask_app.app_context():
        job = Job(user_id=app["user1_id"], tool="qr_code", status="running")
        db.session.add(job)
        db.session.commit()
        job_id = job.id

        stop_file = os.path.join(flask_app.config["STORAGE_ROOT"], "stop_grandchild.txt")
        # Child exits, but grandchild keeps stdout pipe open (delayed EOF) until stop_file appears.
        grandchild = (
            "import time,os,sys\n"
            "sf=sys.argv[1]\n"
            "end=time.time()+30\n"
            "while time.time()<end and not os.path.exists(sf):\n"
            "    time.sleep(0.05)\n"
        )
        script = (
            "import subprocess, sys, time, os\n"
            f"sf={stop_file!r}\n"
            f"gc={grandchild!r}\n"
            "subprocess.Popen([sys.executable, '-c', gc, sf], stdout=sys.stdout, stderr=sys.stderr)\n"
            "sys.stdout.flush(); sys.stderr.flush()\n"
            "time.sleep(0.1)\n"
        )
        cmd = [sys.executable, "-c", script]

        def mark_cancel_when_dead():
            deadline = time.time() + 10
            proc = None
            while time.time() < deadline:
                from app.tools.tasks import _JOB_PROCS, _JOB_PROCS_LOCK
                with _JOB_PROCS_LOCK:
                    procs = list(_JOB_PROCS.get(job_id, set()))
                if procs:
                    proc = procs[0]
                    break
                time.sleep(0.05)
            assert proc is not None
            deadline = time.time() + 10
            while time.time() < deadline:
                if proc.poll() is not None:
                    break
                time.sleep(0.05)
            assert proc.poll() is not None, "tracked process did not exit"
            with flask_app.app_context():
                j = db.session.get(Job, job_id)
                j.status = "cancelling"
                db.session.commit()

        t = threading.Thread(target=mark_cancel_when_dead, daemon=True)
        t.start()
        start = time.time()
        try:
            with caplog.at_level("INFO", logger="app"):
                with pytest.raises(TaskCancelledError):
                    run_job_command(cmd, job_id=job_id, check=True, capture_output=True, text=True, cancel_poll_interval=0.1)
            elapsed = time.time() - start
            t.join(timeout=10)
            # The dead-process branch must skip communicate() (no EOF wait). Allow generous bound for Windows tree-kill overhead.
            assert elapsed < 15, f"dead-process cancellation hung: {elapsed}s"
            assert any("communicate_skipped_process_dead" in r.message for r in caplog.records), (
                "expected dead-process communicate skip")
        finally:
            with open(stop_file, "w", encoding="utf-8") as f:
                f.write("stop")


def test_cleanup_only_job_output_sentinel_untouched(app):
    """E: cleanup removes only job output/uploads dirs; unrelated sentinel is untouched."""
    from app.tools.routes import _cleanup_job_files

    flask_app = app["app"]
    with flask_app.app_context():
        user_id = app["user1_id"]
        job = Job(user_id=user_id, tool="test_long_ffmpeg_cancel", status="cancelled")
        db.session.add(job)
        db.session.commit()
        root = flask_app.config["STORAGE_ROOT"]
        out_dir = os.path.join(root, "temp_cancel_test", str(job.id))
        os.makedirs(out_dir, exist_ok=True)
        out_file = os.path.join(out_dir, "out.mp4")
        with open(out_file, "wb") as f:
            f.write(b"fake")
        job.result_path = os.path.relpath(out_file, root)
        db.session.commit()

        sentinel = os.path.join(root, "SENTINEL_DO_NOT_DELETE.txt")
        with open(sentinel, "w", encoding="utf-8") as f:
            f.write("keep-me")

        _cleanup_job_files(job)

        assert not os.path.exists(out_dir)
        assert os.path.exists(sentinel)
        assert open(sentinel, encoding="utf-8").read() == "keep-me"


def test_handle_task_failure_cancel_preserves_sentinel(app):
    """E: TaskCancelledError cleanup targets only job out_dir and leaves sentinel untouched."""
    from app.tools.tasks import handle_task_failure, TaskCancelledError

    flask_app = app["app"]
    with flask_app.app_context():
        user_id = app["user1_id"]
        job = Job(user_id=user_id, tool="test_long_ffmpeg_cancel", status="running")
        db.session.add(job)
        db.session.commit()

        root = flask_app.config["STORAGE_ROOT"]
        out_dir = os.path.join(root, "temp_cancel_test", str(job.id))
        os.makedirs(out_dir, exist_ok=True)
        with open(os.path.join(out_dir, "out.mp4"), "wb") as f:
            f.write(b"fake")
        sentinel = os.path.join(root, "SENTINEL_DO_NOT_DELETE.txt")
        with open(sentinel, "w", encoding="utf-8") as f:
            f.write("keep-me")

        handle_task_failure(job.id, "Test", TaskCancelledError("cancelled"), out_dir=out_dir)

        db.session.expire_all()
        job2 = db.session.get(Job, job.id)
        assert job2.status == "cancelled"
        assert not os.path.exists(out_dir)
        assert os.path.exists(sentinel)
        assert open(sentinel, encoding="utf-8").read() == "keep-me"
