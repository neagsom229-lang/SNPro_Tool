import json

import pytest

from app import create_app


class _FakeRedis:
    def __init__(self, ok=True):
        self.ok = ok

    def ping(self):
        if not self.ok:
            raise RuntimeError("boom")
        return True


class _FakeInspect:
    def __init__(self, active_queues=None, exc=None):
        self._active_queues = active_queues
        self._exc = exc

    def active_queues(self):
        if self._exc:
            raise self._exc
        return self._active_queues


class _FakeControl:
    def __init__(self, inspect_obj):
        self._inspect_obj = inspect_obj

    def inspect(self, timeout=1.0):
        return self._inspect_obj


class _FakeConf:
    task_default_queue = "light"
    task_routes = {
        "app.tools.tasks.task_auto_edit_video": {"queue": "heavy"},
        "app.tools.tasks.task_enhance_video": {"queue": "heavy"},
        "app.tools.tasks.task_images_to_video": {"queue": "heavy"},
        "app.tools.tasks.task_speech_to_text": {"queue": "whisper"},
        "app.tools.tasks.translate_speech_task": {"queue": "whisper"},
        "app.tools.tasks.task_translate_video_speech": {"queue": "whisper"},
    }


class _FakeCelery:
    def __init__(self, inspect_obj):
        self.conf = _FakeConf()
        self.control = _FakeControl(inspect_obj)


@pytest.fixture
def app(monkeypatch):
    monkeypatch.setenv("FLASK_SKIP_DOTENV", "1")
    monkeypatch.setenv("DATABASE_URL", "sqlite:///:memory:")
    import config as config_module
    old_db = config_module.Config.SQLALCHEMY_DATABASE_URI
    config_module.Config.SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    flask_app = create_app()
    flask_app.config["TESTING"] = True
    flask_app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///:memory:"
    try:
        yield flask_app
    finally:
        config_module.Config.SQLALCHEMY_DATABASE_URI = old_db


@pytest.fixture
def client(app):
    return app.test_client()


def _patch_redis(monkeypatch, ok=True):
    import app.main.routes as main_routes
    monkeypatch.setattr(main_routes, "Redis", None, raising=False)
    # patch redis.Redis.from_url import path used inside function
    import redis
    monkeypatch.setattr(redis.Redis, "from_url", staticmethod(lambda *a, **k: _FakeRedis(ok=ok)))


def _patch_ffmpeg(monkeypatch, ok=True):
    import subprocess as _subprocess
    real_run = _subprocess.run

    def fake_run(cmd, *a, **k):
        if cmd and cmd[0] == "ffmpeg":
            if not ok:
                raise RuntimeError("ffmpeg missing")
            class R:
                returncode = 0
            return R()
        return real_run(cmd, *a, **k)

    monkeypatch.setattr(_subprocess, "run", fake_run)


def _patch_celery(monkeypatch, active_queues=None, exc=None):
    fake = _FakeCelery(_FakeInspect(active_queues=active_queues, exc=exc))
    import extensions
    monkeypatch.setattr(extensions, "celery", fake)


def test_healthz_liveness_alive_even_when_workers_missing(monkeypatch, client):
    _patch_redis(monkeypatch, ok=True)
    _patch_celery(monkeypatch, active_queues=None)
    res = client.get("/healthz")
    assert res.status_code == 200
    data = res.get_json()
    assert data["status"] == "alive"
    assert data["db"] == "ok"
    assert data["redis"] == "ok"
    assert data["worker_status"] == "no workers"
    assert data["queues"]["missing"] == ["heavy", "light", "whisper"]
    assert "CELERY_BROKER_URL" not in json.dumps(data)
    assert "redis://localhost" not in json.dumps(data).lower()


def test_readyz_200_when_all_required_queues_covered(monkeypatch, client):
    _patch_redis(monkeypatch, ok=True)
    _patch_ffmpeg(monkeypatch, ok=True)
    _patch_celery(monkeypatch, active_queues={"worker@a": [{"name": "light"}, {"name": "heavy"}, {"name": "whisper"}]})
    res = client.get("/readyz")
    assert res.status_code == 200
    data = res.get_json()
    assert data["ready"] is True
    assert data["worker"] == "ok"
    assert data["queues"]["missing"] == []
    assert data["queues"]["subscribed"] == {"heavy": True, "light": True, "whisper": True}


@pytest.mark.parametrize("missing_queue,active", [
    ("whisper", {"worker@a": [{"name": "light"}, {"name": "heavy"}]}),
    ("heavy", {"worker@a": [{"name": "light"}, {"name": "whisper"}]}),
    ("light", {"worker@a": [{"name": "heavy"}, {"name": "whisper"}]}),
])
def test_readyz_503_when_required_queue_missing(monkeypatch, client, missing_queue, active):
    _patch_redis(monkeypatch, ok=True)
    _patch_ffmpeg(monkeypatch, ok=True)
    _patch_celery(monkeypatch, active_queues=active)
    res = client.get("/readyz")
    assert res.status_code == 503
    data = res.get_json()
    assert data["ready"] is False
    assert data["worker"] == "error"
    assert missing_queue in data["queues"]["missing"]
    assert data["queues"]["subscribed"][missing_queue] is False


def test_readyz_503_when_worker_ping_only_not_queue_proof(monkeypatch, client):
    # No active_queues reported => cannot prove queue coverage.
    _patch_redis(monkeypatch, ok=True)
    _patch_ffmpeg(monkeypatch, ok=True)
    _patch_celery(monkeypatch, active_queues={})
    res = client.get("/readyz")
    assert res.status_code == 503
    data = res.get_json()
    assert data["ready"] is False
    assert data["worker_reason"] == "no workers"


def test_readyz_503_when_worker_unavailable_healthz_still_alive(monkeypatch, client):
    _patch_redis(monkeypatch, ok=True)
    _patch_ffmpeg(monkeypatch, ok=True)
    _patch_celery(monkeypatch, active_queues=None)
    ready = client.get("/readyz")
    live = client.get("/healthz")
    assert ready.status_code == 503
    assert ready.get_json()["ready"] is False
    assert live.status_code == 200
    assert live.get_json()["status"] == "alive"


def test_readyz_fails_safely_on_inspection_timeout(monkeypatch, client):
    _patch_redis(monkeypatch, ok=True)
    _patch_ffmpeg(monkeypatch, ok=True)
    _patch_celery(monkeypatch, exc=TimeoutError("timeout"))
    res = client.get("/readyz")
    assert res.status_code == 503
    data = res.get_json()
    assert data["ready"] is False
    assert data["worker_reason"] == "inspection failed"
    assert "timeout" not in json.dumps(data).lower()  # no raw exception leak


def test_readyz_multiple_workers_combined_coverage(monkeypatch, client):
    _patch_redis(monkeypatch, ok=True)
    _patch_ffmpeg(monkeypatch, ok=True)
    _patch_celery(monkeypatch, active_queues={
        "worker@a": [{"name": "light"}],
        "worker@b": [{"name": "heavy"}, {"name": "whisper"}],
    })
    res = client.get("/readyz")
    assert res.status_code == 200
    data = res.get_json()
    assert data["ready"] is True
    assert data["queues"]["missing"] == []
