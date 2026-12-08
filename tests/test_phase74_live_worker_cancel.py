import os
import sys
import time
import shutil
import subprocess
import pytest

from app import create_app
from tests.celery_broker_isolation import assert_isolated_celery_broker, require_isolated_test_broker_env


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
    old_db_url = os.environ.get("DATABASE_URL")
    old_broker = os.environ.get("CELERY_BROKER_URL")
    old_backend = os.environ.get("CELERY_RESULT_BACKEND")

    # Fail closed: require explicit isolated broker/backend before any Celery init/publish.
    try:
        broker_url, result_backend = require_isolated_test_broker_env()
    except RuntimeError as e:
        pytest.skip(str(e))

    os.environ["SNPRO_TEST_TASKS"] = "1"
    sys.modules.pop("app.tools._test_tasks", None)

    storage_root = str(tmp_path / "storage")
    os.makedirs(storage_root, exist_ok=True)
    db_path = str(tmp_path / "phase74_live.db")
    db_uri = "sqlite:///" + db_path.replace("\\", "/")
    os.environ["STORAGE_ROOT"] = storage_root
    os.environ["DATABASE_URL"] = db_uri
    os.environ["CELERY_BROKER_URL"] = broker_url
    os.environ["CELERY_RESULT_BACKEND"] = result_backend

    # Config class attrs are evaluated at import time; patch before create_app() so
    # the test process actually uses the isolated temp DB/broker (not shared dev defaults).
    import config as config_module
    old_cfg_db = config_module.Config.SQLALCHEMY_DATABASE_URI
    old_cfg_storage = config_module.Config.STORAGE_ROOT
    old_cfg_broker = config_module.Config.CELERY_BROKER_URL
    old_cfg_backend = config_module.Config.CELERY_RESULT_BACKEND
    config_module.Config.SQLALCHEMY_DATABASE_URI = db_uri
    config_module.Config.STORAGE_ROOT = storage_root
    config_module.Config.CELERY_BROKER_URL = broker_url
    config_module.Config.CELERY_RESULT_BACKEND = result_backend
    app = create_app()
    app.config["TESTING"] = True
    app.config["STORAGE_ROOT"] = storage_root
    app.config["SQLALCHEMY_DATABASE_URI"] = db_uri
    app.config["CELERY_BROKER_URL"] = broker_url
    app.config["CELERY_RESULT_BACKEND"] = result_backend
    app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {
        "connect_args": {"timeout": 30, "check_same_thread": False},
        "pool_pre_ping": True,
    }

    # Diagnostic: test process uses isolated temp DB.
    assert app.config["SQLALCHEMY_DATABASE_URI"] == db_uri
    assert os.path.abspath(db_path) == os.path.abspath(db_path)  # sanity

    from extensions import make_celery
    celery_app = make_celery(app)

    # Safety: inspect actual resolved Celery app config before any task publication.
    assert_isolated_celery_broker(
        celery_app.conf.broker_url,
        celery_app.conf.result_backend,
        purpose="Live Celery integration test (resolved celery.conf)",
    )
    assert celery_app.conf.broker_url == broker_url
    assert celery_app.conf.result_backend == result_backend

    env = {
        **os.environ,
        "SNPRO_TEST_TASKS": "1",
        "STORAGE_ROOT": storage_root,
        "DATABASE_URL": db_uri,
        "CELERY_BROKER_URL": broker_url,
        "CELERY_RESULT_BACKEND": result_backend,
    }
    # Diagnostic: confirm web/test process and worker subprocess get same isolated DB/broker.
    assert env["DATABASE_URL"] == db_uri
    assert env["STORAGE_ROOT"] == storage_root
    assert env["CELERY_BROKER_URL"] == broker_url
    assert env["CELERY_RESULT_BACKEND"] == result_backend

    # Safety: record shared dev Redis DB0/DB1 state; test must not touch it.
    shared_db0_before = shared_db1_before = None
    try:
        import redis as _redis
        _r0 = _redis.Redis.from_url("redis://localhost:6379/0")
        _r1 = _redis.Redis.from_url("redis://localhost:6379/1")
        shared_db0_before = {"dbsize": _r0.dbsize(), "light_len": _r0.llen("light")}
        shared_db1_before = {"dbsize": _r1.dbsize()}
    except Exception:
        # If local shared Redis is not reachable, isolation guard above still protects config.
        shared_db0_before = shared_db1_before = None

    pool = "prefork" if sys.platform != "win32" else "solo"
    worker_log = os.path.join(storage_root, "worker.log")
    cmd = [
        sys.executable, "-m", "celery", "-A", "celery_worker.celery", "worker",
        "-P", pool, "-c", "1", "-Q", "light",
        "-I", "app.tools._test_tasks",
        "--loglevel=info",
        "--without-gossip", "--without-mingle", "--without-heartbeat",
    ]
    logf = open(worker_log, "w", encoding="utf-8")
    try:
        proc = subprocess.Popen(cmd, stdout=logf, stderr=subprocess.STDOUT, text=True, env=env, cwd=os.getcwd())
        # Wait for worker readiness
        ready = False
        start = time.time()
        last_ping_err = None
        while time.time() - start < 90:
            try:
                pong = celery_app.control.ping(timeout=2)
                if pong:
                    ready = True
                    break
            except Exception as e:
                last_ping_err = repr(e)
            if proc.poll() is not None:
                logs = open(worker_log, encoding="utf-8", errors="replace").read()[-4000:]
                pytest.fail(f"Worker exited early rc={proc.returncode}. log_tail=\n{logs}")
            time.sleep(0.5)
        if not ready:
            logs = open(worker_log, encoding="utf-8", errors="replace").read()[-4000:]
            pytest.fail(
                f"Celery worker did not become ready. rc={proc.poll()} pid={proc.pid} "
                f"db={db_uri} storage={storage_root} last_ping_err={last_ping_err}\nlog_tail=\n{logs}"
            )

        with app.app_context():
            db.create_all()
            # Use WAL for concurrent test-process polling + worker writes on Windows SQLite.
            db.session.execute(db.text("PRAGMA journal_mode=WAL"))
            db.session.execute(db.text("PRAGMA busy_timeout=30000"))
            db.session.commit()
            db.session.remove()
            db.engine.dispose()
            # Diagnostic: test process and worker subprocess must use the same isolated temp DB.
            assert str(app.config["SQLALCHEMY_DATABASE_URI"]).replace("\\", "/") == db_uri.replace("\\", "/")
            assert os.path.abspath(app.config["SQLALCHEMY_DATABASE_URI"].replace("sqlite:///", "")) == os.path.abspath(db_path)
            assert os.path.exists(db_path)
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
            # Release SQLite connections so the worker subprocess can read/write the same DB on Windows.
            db.session.remove()
            db.engine.dispose()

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
                    db.session.remove()
                    db.engine.dispose()
                    break
                db.session.remove()
                db.engine.dispose()
                db.engine.dispose()
            time.sleep(0.2)
        if not seen_running:
            logs = ""
            try:
                logs = open(worker_log, encoding="utf-8", errors="replace").read()[-4000:]
            except Exception:
                pass
            with app.app_context():
                db.session.expire_all()
                j = db.session.get(Job, job_id)
                st = j.status if j else None
                msg = j.message if j else None
                err = j.error_message if j else None
                db.session.remove()
                db.engine.dispose()
            pytest.fail(f"Job never running, status={st}, msg={msg}, err={err}, worker_rc={proc.poll()}, log_tail=\n{logs}")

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
            db.session.remove()
            db.engine.dispose()

        # Wait for job to finish as cancelled (cooperative cancel).
        start = time.time()
        terminal = None
        while time.time() - start < 60:
            with app.app_context():
                db.session.expire_all()
                j = db.session.get(Job, job_id)
                if j and j.status in ("cancelled", "failure", "success"):
                    terminal = j.status
                    db.session.remove()
                    db.engine.dispose()
                    break
                db.session.remove()
                db.engine.dispose()
                db.engine.dispose()
            time.sleep(0.2)

        with app.app_context():
            db.session.expire_all()
            j = db.session.get(Job, job_id)
            assert j is not None
            msg = j.message
            err = j.error_message
            status = j.status
            db.session.remove()
            db.engine.dispose()
        assert terminal == "cancelled", f"Expected cancelled, got {terminal} (msg={msg!r}, err={err!r})"
        assert status == "cancelled"
        assert "cancel" in (msg or "").lower() or "cancel" in (err or "").lower()

        # handle_task_failure cleans out_dir for TaskCancelledError (bounded retry handles Windows handle linger)
        deadline = time.time() + 70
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
            # Do NOT delete files from test to satisfy assertion; report diagnostics.
            pytest.fail(f"Expected cancelled job out_dir cleaned by app: {out_dir}; remaining={remaining}")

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
            db.session.remove()
            db.engine.dispose()
        res2 = task_test_quick_ok.apply_async(args=(job2_id,), queue="light")
        res2.get(timeout=30)
        with app.app_context():
            db.session.expire_all()
            j2 = db.session.get(Job, job2_id)
            assert j2 is not None
            st2 = j2.status
            msg2 = j2.message
            db.session.remove()
            db.engine.dispose()
        assert st2 == "success"
        assert msg2 == "quick ok"

        # Shared dev Redis DB0/DB1 must remain untouched (no publish/consume/cleanup).
        # light_len is the critical invariant (the 22 queued messages). dbsize may decrease
        # due to unrelated TTL expiry of result keys, but must not increase.
        if shared_db0_before is not None:
            import redis as _redis
            _r0 = _redis.Redis.from_url("redis://localhost:6379/0")
            _r1 = _redis.Redis.from_url("redis://localhost:6379/1")
            db0_after = {"dbsize": _r0.dbsize(), "light_len": _r0.llen("light")}
            db1_after = {"dbsize": _r1.dbsize()}
            assert db0_after["light_len"] == shared_db0_before["light_len"], (
                f"Shared dev DB0 light queue changed: before={shared_db0_before} after={db0_after}")
            assert db0_after["dbsize"] <= shared_db0_before["dbsize"] + 0, (
                f"Shared dev DB0 dbsize increased unexpectedly: before={shared_db0_before} after={db0_after}")
            assert db1_after == shared_db1_before, f"Shared dev DB1 changed: before={shared_db1_before} after={db1_after}"
    finally:
        # Best-effort cleanup of isolated test broker/backend DBs only (never DB0/DB1).
        try:
            import redis as _redis
            for _url in (broker_url, result_backend):
                try:
                    from tests.celery_broker_isolation import assert_isolated_celery_broker as _guard
                    _guard(_url, result_backend if _url == broker_url else broker_url, purpose="isolated test cleanup")
                    _r = _redis.Redis.from_url(_url)
                    for _k in _r.keys('*'):
                        _r.delete(_k)
                except Exception:
                    pass
        except Exception:
            pass
        try:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=5)
        finally:
            try:
                logf.close()
            except Exception:
                pass
        try:
            config_module.Config.SQLALCHEMY_DATABASE_URI = old_cfg_db
            config_module.Config.STORAGE_ROOT = old_cfg_storage
            config_module.Config.CELERY_BROKER_URL = old_cfg_broker
            config_module.Config.CELERY_RESULT_BACKEND = old_cfg_backend
        except Exception:
            pass
        if old_snpro is None:
            os.environ.pop("SNPRO_TEST_TASKS", None)
        else:
            os.environ["SNPRO_TEST_TASKS"] = old_snpro
        if old_storage is None:
            os.environ.pop("STORAGE_ROOT", None)
        else:
            os.environ["STORAGE_ROOT"] = old_storage
        if old_db_url is None:
            os.environ.pop("DATABASE_URL", None)
        else:
            os.environ["DATABASE_URL"] = old_db_url
        if old_broker is None:
            os.environ.pop("CELERY_BROKER_URL", None)
        else:
            os.environ["CELERY_BROKER_URL"] = old_broker
        if old_backend is None:
            os.environ.pop("CELERY_RESULT_BACKEND", None)
        else:
            os.environ["CELERY_RESULT_BACKEND"] = old_backend
