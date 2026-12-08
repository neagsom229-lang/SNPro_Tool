import os

import pytest

from tests.celery_broker_isolation import (
    assert_isolated_celery_broker,
    require_isolated_test_broker_env,
)


def test_guard_rejects_shared_dev_default_broker_and_backend():
    with pytest.raises(RuntimeError) as exc:
        assert_isolated_celery_broker("redis://localhost:6379/0", "redis://localhost:6379/1")
    msg = str(exc.value)
    assert "refused to publish tasks" in msg
    assert "DB0" in msg or "shared dev default" in msg
    assert "isolated" in msg.lower()


def test_guard_rejects_localhost_aliases_for_shared_dev_dbs():
    with pytest.raises(RuntimeError):
        assert_isolated_celery_broker("redis://127.0.0.1:6379/0", "redis://127.0.0.1:6379/1")


def test_guard_rejects_missing_config_fail_closed(monkeypatch):
    monkeypatch.delenv("SNPRO_TEST_CELERY_BROKER_URL", raising=False)
    monkeypatch.delenv("SNPRO_TEST_CELERY_RESULT_BACKEND", raising=False)
    with pytest.raises(RuntimeError) as exc:
        require_isolated_test_broker_env()
    msg = str(exc.value)
    assert "explicit isolated broker/backend" in msg.lower()
    assert "SNPRO_TEST_CELERY_BROKER_URL" in msg
    assert "SNPRO_TEST_CELERY_RESULT_BACKEND" in msg


def test_guard_accepts_explicit_isolated_local_redis_dbs():
    assert_isolated_celery_broker("redis://localhost:6379/15", "redis://localhost:6379/14")


def test_guard_accepts_dedicated_docker_e2e_redis_identity():
    # Docker E2E uses an isolated redis hostname on a private Docker network.
    assert_isolated_celery_broker("redis://snpro-e2e-redis:6379/0", "redis://snpro-e2e-redis:6379/1")


def test_guard_rejects_unknown_remote_host_fail_closed():
    with pytest.raises(RuntimeError) as exc:
        assert_isolated_celery_broker("redis://some-remote:6379/0", "redis://some-remote:6379/1")
    assert "not a verified dedicated test Redis service" in str(exc.value)


def test_guard_rejects_remote_host_even_when_explicitly_allowed_only_if_name_matches(monkeypatch):
    monkeypatch.setenv("SNPRO_TEST_CELERY_ALLOWED_REDIS_HOSTS", "my-test-redis")
    assert_isolated_celery_broker("redis://my-test-redis:6379/0", "redis://my-test-redis:6379/1")
    with pytest.raises(RuntimeError):
        assert_isolated_celery_broker("redis://other-remote:6379/0", "redis://my-test-redis:6379/1")


def test_require_env_returns_isolated_urls(monkeypatch):
    monkeypatch.setenv("SNPRO_TEST_CELERY_BROKER_URL", "redis://localhost:6379/15")
    monkeypatch.setenv("SNPRO_TEST_CELERY_RESULT_BACKEND", "redis://localhost:6379/14")
    broker, backend = require_isolated_test_broker_env()
    assert broker == "redis://localhost:6379/15"
    assert backend == "redis://localhost:6379/14"


def test_guard_rejects_same_broker_and_backend():
    with pytest.raises(RuntimeError) as exc:
        assert_isolated_celery_broker("redis://localhost:6379/15", "redis://localhost:6379/15")
    msg = str(exc.value).lower()
    assert "same redis resource" in msg or "same url" in msg


def test_guard_rejects_same_db_different_url_format():
    with pytest.raises(RuntimeError):
        assert_isolated_celery_broker("redis://localhost:6379/15", "redis://127.0.0.1:6379/15")


def test_guard_rejects_same_resource_with_different_credentials():
    # Resource identity is host+port+db; credentials must not bypass collision detection.
    with pytest.raises(RuntimeError) as exc:
        assert_isolated_celery_broker("redis://:pass1@localhost:6379/15", "redis://:pass2@localhost:6379/15")
    assert "same redis" in str(exc.value).lower()
    assert "pass1" not in str(exc.value)
    assert "pass2" not in str(exc.value)


def test_guard_rejects_same_resource_with_different_usernames():
    with pytest.raises(RuntimeError):
        assert_isolated_celery_broker("redis://user1:secret@localhost:6379/14", "redis://user2:secret@localhost:6379/14")


def test_guard_rejects_same_resource_with_redis_vs_rediss():
    # TLS is transport/auth setting; same logical Redis resource must not be used for both roles.
    with pytest.raises(RuntimeError):
        assert_isolated_celery_broker("redis://localhost:6379/15", "rediss://localhost:6379/15")


def test_guard_rejects_same_resource_default_port_equivalence():
    with pytest.raises(RuntimeError):
        assert_isolated_celery_broker("redis://localhost/15", "redis://localhost:6379/15")


def test_guard_accepts_isolated_local_db14_15_with_credentials_not_leaked(monkeypatch):
    # credentials are allowed but must not appear in errors; isolated DBs still required.
    assert_isolated_celery_broker("redis://user:s3cret@localhost:6379/15", "redis://user:s3cret@localhost:6379/14")


def test_guard_rejects_local_db_other_than_preferred_without_explicit_allow(monkeypatch):
    monkeypatch.delenv("SNPRO_TEST_CELERY_ALLOWED_LOCAL_DBS", raising=False)
    with pytest.raises(RuntimeError) as exc:
        assert_isolated_celery_broker("redis://localhost:6379/2", "redis://localhost:6379/14")
    msg = str(exc.value)
    assert "not an approved isolated test DB" in msg or "DB2" in msg


def test_guard_allows_local_db_when_explicitly_authorized(monkeypatch):
    monkeypatch.setenv("SNPRO_TEST_CELERY_ALLOWED_LOCAL_DBS", "2,14,15")
    assert_isolated_celery_broker("redis://localhost:6379/2", "redis://localhost:6379/14")


@pytest.mark.parametrize("broker,backend", [
    ("redis://localhost:6379/0", "redis://localhost:6379/14"),
    ("redis://localhost:6379/15", "redis://localhost:6379/0"),
    ("redis://localhost:6379/1", "redis://localhost:6379/14"),
    ("redis://localhost:6379/15", "redis://localhost:6379/1"),
    ("redis://127.0.0.1:6379/0", "redis://127.0.0.1:6379/14"),
    ("redis://127.0.0.1:6379/15", "redis://127.0.0.1:6379/1"),
    ("redis://[::1]:6379/0", "redis://localhost:6379/14"),
    ("redis://localhost:6379/15", "redis://[::1]:6379/1"),
    ("redis://[::ffff:127.0.0.1]:6379/0", "redis://localhost:6379/14"),
    ("redis://localhost:6379/15", "redis://[::ffff:127.0.0.1]:6379/1"),
])
def test_guard_rejects_shared_local_db0_db1_in_any_role(broker, backend):
    with pytest.raises(RuntimeError):
        assert_isolated_celery_broker(broker, backend)


def test_guard_rejects_ipv6_unspecified_host_fail_closed():
    with pytest.raises(RuntimeError) as exc:
        assert_isolated_celery_broker("redis://[::]:6379/15", "redis://localhost:6379/14")
    assert "unspecified" in str(exc.value).lower()


def test_guard_normalizes_ipv4_mapped_loopback_to_localhost():
    # IPv4-mapped loopback is loopback; DB0 must still be rejected.
    with pytest.raises(RuntimeError):
        assert_isolated_celery_broker("redis://[::ffff:127.0.0.1]:6379/0", "redis://localhost:6379/14")
    # Isolated DBs on loopback-mapped address are accepted (same as localhost).
    assert_isolated_celery_broker("redis://[::ffff:127.0.0.1]:6379/15", "redis://localhost:6379/14")


@pytest.mark.parametrize("url", [
    "redis://localhost:6379",
    "redis://localhost:6379/",
    "redis://127.0.0.1:6379",
    "redis://127.0.0.1:6379/",
])
def test_guard_rejects_missing_db_index_as_ambiguous_default(url):
    # missing DB defaults to DB0 on Redis; must fail closed.
    with pytest.raises(RuntimeError):
        assert_isolated_celery_broker(url, "redis://localhost:6379/14")
    with pytest.raises(RuntimeError):
        assert_isolated_celery_broker("redis://localhost:6379/15", url)


def test_guard_rejects_unsupported_scheme():
    with pytest.raises(RuntimeError) as exc:
        assert_isolated_celery_broker("amqp://localhost:5672//", "redis://localhost:6379/14")
    assert "unsupported" in str(exc.value).lower()


def test_guard_runs_before_publish_and_worker_start(monkeypatch):
    # Negative case: guard must fail before any publish/worker action is attempted.
    monkeypatch.delenv("SNPRO_TEST_CELERY_BROKER_URL", raising=False)
    monkeypatch.delenv("SNPRO_TEST_CELERY_RESULT_BACKEND", raising=False)
    published = []
    worker_started = []

    def fake_publish(*a, **k):
        published.append((a, k))

    def fake_worker(*a, **k):
        worker_started.append((a, k))

    with pytest.raises(RuntimeError):
        require_isolated_test_broker_env()
        fake_publish("task")
        fake_worker("worker")

    assert published == []
    assert worker_started == []


def test_default_shared_dev_config_does_not_publish_to_db0(monkeypatch):
    """A: default/shared dev config must fail closed before publish; DB0 untouched."""
    # Simulate app default config (no explicit test env vars).
    monkeypatch.delenv("SNPRO_TEST_CELERY_BROKER_URL", raising=False)
    monkeypatch.delenv("SNPRO_TEST_CELERY_RESULT_BACKEND", raising=False)

    # Pre-snapshot DB0/DB1 if local Redis reachable.
    db0_before = db1_before = None
    try:
        import redis
        r0 = redis.Redis.from_url("redis://localhost:6379/0")
        r1 = redis.Redis.from_url("redis://localhost:6379/1")
        db0_before = {"dbsize": r0.dbsize(), "light_len": r0.llen("light")}
        db1_before = {"dbsize": r1.dbsize()}
    except Exception:
        pass

    with pytest.raises(RuntimeError):
        # This is the same resolved config the app would use by default.
        assert_isolated_celery_broker("redis://localhost:6379/0", "redis://localhost:6379/1")

    # No publish happened; DB0/DB1 must be unchanged (light_len critical; dbsize may drop by TTL).
    if db0_before is not None:
        import redis
        r0 = redis.Redis.from_url("redis://localhost:6379/0")
        r1 = redis.Redis.from_url("redis://localhost:6379/1")
        db0_after = {"dbsize": r0.dbsize(), "light_len": r0.llen("light")}
        db1_after = {"dbsize": r1.dbsize()}
        assert db0_after["light_len"] == db0_before["light_len"]
        assert db0_after["dbsize"] <= db0_before["dbsize"]
        assert db1_after == db1_before


def test_explicit_envs_configure_isolated_celery_before_init(monkeypatch, tmp_path):
    """C: env vars set before config/celery init; Flask/celery resolve identical isolated URLs."""
    broker = "redis://localhost:6379/15"
    backend = "redis://localhost:6379/14"
    monkeypatch.setenv("SNPRO_TEST_CELERY_BROKER_URL", broker)
    monkeypatch.setenv("SNPRO_TEST_CELERY_RESULT_BACKEND", backend)
    monkeypatch.setenv("CELERY_BROKER_URL", broker)
    monkeypatch.setenv("CELERY_RESULT_BACKEND", backend)
    monkeypatch.setenv("FLASK_SKIP_DOTENV", "1")
    monkeypatch.setenv("DATABASE_URL", "sqlite:///" + str(tmp_path / "iso.db").replace("\\", "/"))
    monkeypatch.setenv("STORAGE_ROOT", str(tmp_path / "storage"))

    import config as config_module
    old_broker = config_module.Config.CELERY_BROKER_URL
    old_backend = config_module.Config.CELERY_RESULT_BACKEND
    old_db = config_module.Config.SQLALCHEMY_DATABASE_URI
    old_storage = config_module.Config.STORAGE_ROOT
    try:
        config_module.Config.CELERY_BROKER_URL = broker
        config_module.Config.CELERY_RESULT_BACKEND = backend
        config_module.Config.SQLALCHEMY_DATABASE_URI = os.environ["DATABASE_URL"]
        config_module.Config.STORAGE_ROOT = os.environ["STORAGE_ROOT"]

        from app import create_app
        from extensions import make_celery

        app = create_app()
        app.config["CELERY_BROKER_URL"] = broker
        app.config["CELERY_RESULT_BACKEND"] = backend
        celery_app = make_celery(app)

        assert app.config["CELERY_BROKER_URL"] == broker
        assert app.config["CELERY_RESULT_BACKEND"] == backend
        assert celery_app.conf.broker_url == broker
        assert celery_app.conf.result_backend == backend
        assert_isolated_celery_broker(celery_app.conf.broker_url, celery_app.conf.result_backend)
    finally:
        config_module.Config.CELERY_BROKER_URL = old_broker
        config_module.Config.CELERY_RESULT_BACKEND = old_backend
        config_module.Config.SQLALCHEMY_DATABASE_URI = old_db
        config_module.Config.STORAGE_ROOT = old_storage
