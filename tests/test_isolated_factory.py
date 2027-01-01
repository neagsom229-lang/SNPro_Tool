import os
from pathlib import Path
import pytest

from tests.isolated_app import make_isolated_test_config, create_isolated_test_app


def test_isolated_config_uses_temp_sqlite(tmp_path):
    cfg, db_path = make_isolated_test_config(tmp_path, name="x.db")
    assert cfg.SQLALCHEMY_DATABASE_URI.startswith("sqlite:///")
    assert db_path.as_posix() in cfg.SQLALCHEMY_DATABASE_URI.replace("\\", "/")
    assert cfg.ISOLATED_TEST_DB is True
    assert str(tmp_path.resolve()) == cfg.ISOLATED_TEST_DB_ROOT


def test_create_isolated_test_app_binds_sqlite_temp_db(tmp_path):
    app, db, limiter, db_path = create_isolated_test_app(tmp_path, name="app.db")
    with app.app_context():
        url = str(db.engine.url)
    assert url.startswith("sqlite")
    assert db_path.as_posix() in url.replace("\\", "/")


def test_isolated_guard_rejects_non_sqlite(monkeypatch, tmp_path):
    os.environ.setdefault("FLASK_SKIP_DOTENV", "1")
    from config import Config
    from app import create_app

    class BadConfig(Config):
        TESTING = True
        ISOLATED_TEST_DB = True
        ISOLATED_TEST_DB_ROOT = str(tmp_path.resolve())
        SQLALCHEMY_DATABASE_URI = "postgresql://example.invalid/db"
    with pytest.raises(RuntimeError):
        create_app(config_class=BadConfig)


def test_isolated_guard_rejects_outside_root(tmp_path):
    os.environ.setdefault("FLASK_SKIP_DOTENV", "1")
    from config import Config
    from app import create_app
    outside = Path(tmp_path.parent) / "outside.db"

    class BadConfig(Config):
        TESTING = True
        ISOLATED_TEST_DB = True
        ISOLATED_TEST_DB_ROOT = str(tmp_path.resolve())
        SQLALCHEMY_DATABASE_URI = f"sqlite:///{outside.as_posix()}"
    with pytest.raises(RuntimeError):
        create_app(config_class=BadConfig)


def test_pytest_mode_rejects_unmarked_config(tmp_path):
    os.environ.setdefault("FLASK_SKIP_DOTENV", "1")
    from config import Config
    from app import create_app

    class BadConfig(Config):
        TESTING = True
        SQLALCHEMY_DATABASE_URI = f"sqlite:///{(tmp_path/'x.db').as_posix()}"
    with pytest.raises(RuntimeError, match="isolated test configuration is required"):
        create_app(config_class=BadConfig)


def test_global_config_not_mutated(tmp_path):
    from config import Config
    before = Config.SQLALCHEMY_DATABASE_URI
    make_isolated_test_config(tmp_path, name="x2.db")
    assert Config.SQLALCHEMY_DATABASE_URI == before
