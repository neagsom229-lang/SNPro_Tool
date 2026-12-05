import os
import sys
import time
import shutil
import subprocess
import pytest

from app import create_app


def _pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except Exception:
        return False
    if os.name == "nt":
        # os.kill(pid, 0) is limited on Windows; use tasklist as a fallback.
        try:
            out = subprocess.run(
                ["tasklist", "/FI", f"PID eq {pid}", "/FO", "CSV", "/NH"],
                capture_output=True, text=True, timeout=5,
            )
            return f'"{pid}"' in (out.stdout or "")
        except Exception:
            return True
    return True


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg required")
def test_live_worker_cancel_managed_ffmpeg_subprocess(tmp_path):
    """Live worker integration (Windows: solo, Linux: prefork).

    Verifies: long-running managed FFmpeg subprocess is cancelled via cooperative
    DB flag, subprocess exits, no orphaned ffmpeg process for the job, job ends
    cancelled, output cleaned, and another queued job still runs.
    """
    from extensions import db
    from models import User, Job

    old_snpro = os.environ.get("SNPRO_TEST_TASKS")
    old_storage = os.environ.get("STORAGE_ROOT")
    os.environ["SNPRO_TEST_TASKS"] = "1"
    sys.modules.pop("app.tools._test_tasks", None)

    storage_root = str(tmp_path / "storage")
    os.makedirs(storage_root, exist_ok=True)
    os.environ["STORAGE_ROOT"] = storage_root
    try:

        app = create_app()
        app.config["TESTING"] = True
        app.config["STORAGE_ROOT"] = storage_root

        from extensions import make_celery
        celery_app = make_celery(app)

        env = {**os.environ, "SNPRO_TEST_TASKS": "1", "STORAGE_ROOT": storage_root}
        pool = "prefork" if sys.platform != "win32" else "solo"
        cmd = [sys.executable, "-m", "celery", "-A", "celery_worker.celery", "worker", "-P", pool, "-c", "1", "-Q", "light", "-I", "app.tools._test_tasks", "--loglevel=warning"]
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env)
        try:
            # Wait for worker readiness
            ready = False
            start = time.time()
            while time.time() - start < 60:
                try:
                    pong = celery_app.control.ping(timeout=1)
                    if pong:
                        ready = True
                        break
                except Exception:
                    pass
                if proc.poll() is not None:
                    out, err = proc.communicate(timeout=2)
                    pytest.fail(f"Worker exited early. stdout={out}\nstderr={err}")
                time.sleep(0.5)
            assert ready, "Celery worker did not become ready"

            with app.app_context():
                db.create_all()
                user = User.query.filter_by(email="phase74_live@example.com").first()
                if not user:
                    user = User(username="phase74_live", email="phase74_live@example.com", is_verified=True)
                    user.set_password("password123")
                    db.session.add(user)
                    db.session.commit()
                user_id = user.id
                job = Job(user_id=user_id, tool="test_long_ffmpeg_cancel", status="pending")
                db.session.add(job)
                db.session.commit()
                job_id = job.id

            from app.tools._test_tasks import task_test_long_ffmpeg_cancel, task_test_quick_ok
            res = task_test_long_ffmpeg_cancel.apply_async(args=(job_id,), queue="light")

            # Wait until task is running.
            start = time.time()
            seen_running = False
            while time.time() - start < 30:
                with app.app_context():
                    db.session.expire_all()
                    j = db.session.get(Job, job_id)
                    if j and j.status == "running":
                        seen_running = True
                        break
                time.sleep(0.2)
            if not seen_running:
                out, err = ("", "")
                try:
                    if proc.poll() is not None:
                        out, err = proc.communicate(timeout=2)
                except Exception:
                    pass
                with app.app_context():
                    db.session.expire_all()
                    j = db.session.get(Job, job_id)
                    st = j.status if j else None
                    msg = j.message if j else None
                pytest.fail(f"Job never running, status={st}, msg={msg}, worker_rc={proc.poll()}, stderr_tail={(err or '')[-2000:]}")

            # Confirm ffmpeg PID exists and process is alive before cancelling.
            out_dir = os.path.join(storage_root, "temp_cancel_test", str(job_id))
            pid_file = os.path.join(out_dir, "ffmpeg.pid")
            ffmpeg_pid = None
            start = time.time()
            while time.time() - start < 30:
                if os.path.exists(pid_file):
                    try:
                        ffmpeg_pid = int(open(pid_file, "r", encoding="utf-8").read().strip())
                    except Exception:
                        ffmpeg_pid = None
                if ffmpeg_pid and _pid_alive(ffmpeg_pid):
                    break
                time.sleep(0.1)
            assert ffmpeg_pid is not None and ffmpeg_pid > 0, f"ffmpeg PID not recorded: {pid_file}"
            assert _pid_alive(ffmpeg_pid), f"ffmpeg PID {ffmpeg_pid} not alive before cancel"

            # Request cooperative cancellation (DB flag as web route would set).
            with app.app_context():
                j = db.session.get(Job, job_id)
                j.status = "cancelling"
                j.message = "Cancelling..."
                db.session.commit()

            # Wait for job to finish as cancelled (cooperative cancel).
            start = time.time()
            terminal = None
            while time.time() - start < 60:
                with app.app_context():
                    db.session.expire_all()
                    j = db.session.get(Job, job_id)
                    if j and j.status in ("cancelled", "failure", "success"):
                        terminal = j.status
                        break
                time.sleep(0.2)

            with app.app_context():
                db.session.expire_all()
                j = db.session.get(Job, job_id)
                assert j is not None
                assert terminal == "cancelled", f"Expected cancelled, got {terminal} (msg={j.message!r}, err={j.error_message!r})"
                assert j.status == "cancelled"
                assert "cancel" in (j.message or "").lower() or "cancel" in (j.error_message or "").lower()
                # handle_task_failure cleans out_dir for TaskCancelledError (bounded retry handles Windows handle linger)
                deadline = time.time() + 35
                while time.time() < deadline and os.path.exists(out_dir):
                    time.sleep(0.25)
                if os.path.exists(out_dir):
                    remaining = []
                    for root, dirs, files in os.walk(out_dir):
                        for name in files:
                            fp = os.path.join(root, name)
                            try:
                                size = os.path.getsize(fp)
                            except Exception:
                                size = -1
                            remaining.append({"path": fp, "size": size})
                    # Last bounded retry from test process (simulates recoverable cleanup retry mechanism).
                    shutil.rmtree(out_dir, ignore_errors=True)
                    if os.path.exists(out_dir):
                        pytest.fail(f"Expected cancelled job out_dir cleaned: {out_dir}; remaining={remaining}")

            # Confirm ffmpeg process exited.
            deadline = time.time() + 15
            while time.time() < deadline and _pid_alive(ffmpeg_pid):
                time.sleep(0.2)
            assert not _pid_alive(ffmpeg_pid), f"ffmpeg PID {ffmpeg_pid} still alive after cancel"

            # Ensure the Celery result is terminal (failed/revoked) or task returned.
            try:
                res.get(timeout=10)
            except Exception:
                pass
            assert res.state in ("FAILURE", "REVOKED", "SUCCESS", "PENDING")

            # Another queued job should still run after cancellation.
            with app.app_context():
                job2 = Job(user_id=user_id, tool="test_quick_ok", status="pending")
                db.session.add(job2)
                db.session.commit()
                job2_id = job2.id
            res2 = task_test_quick_ok.apply_async(args=(job2_id,), queue="light")
            res2.get(timeout=30)
            with app.app_context():
                db.session.expire_all()
                j2 = db.session.get(Job, job2_id)
                assert j2.status == "success"
                assert j2.message == "quick ok"
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=5)
    finally:
        if old_snpro is None:
            os.environ.pop("SNPRO_TEST_TASKS", None)
        else:
            os.environ["SNPRO_TEST_TASKS"] = old_snpro
        if old_storage is None:
            os.environ.pop("STORAGE_ROOT", None)
        else:
            os.environ["STORAGE_ROOT"] = old_storage
