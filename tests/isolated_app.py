import os
import tempfile
from pathlib import Path

from config import BASE_DIR, Config


def _is_under_root(path: Path, root: Path) -> bool:
    try:
        path_r = path.resolve()
        root_r = root.resolve()
        return os.path.commonpath([str(path_r), str(root_r)]) == str(root_r)
    except Exception:
        return False


def make_isolated_test_config(tmp_path=None, *, name="test.db"):
    """Create an isolated SQLite test config subclass.

    The DB path is allocated before create_app() so db.init_app() binds to it.
    """
    root = Path(tmp_path) if tmp_path else Path(tempfile.mkdtemp(prefix="snpro-test-"))
    root.mkdir(parents=True, exist_ok=True)
    root_resolved = root.resolve()
    # reject symlinked root escaping temp intent
    if root.exists() and root.is_symlink():
        raise RuntimeError("Isolated test DB root must not be a symlink")
    db_path = (root_resolved / name)
    # prevent path traversal via name
    if Path(name).is_absolute() or ".." in Path(name).parts:
        raise RuntimeError("Isolated test DB name must be a simple filename")
    db_path = db_path.resolve()
    if not _is_under_root(db_path, root_resolved):
        raise RuntimeError("Isolated test DB path escapes approved temp root")
    if db_path.exists() and db_path.is_symlink():
        raise RuntimeError("Isolated test DB path must not be a symlink")
    default_db = (Path(BASE_DIR) / "instance" / "snpro.db").resolve()
    if db_path == default_db:
        raise RuntimeError("Isolated test DB cannot use default application DB")
    uri = f"sqlite:///{db_path.as_posix()}"

    class IsolatedTestConfig(Config):
        TESTING = True
        WTF_CSRF_ENABLED = False
        SQLALCHEMY_DATABASE_URI = uri
        SQLALCHEMY_TRACK_MODIFICATIONS = False
        RATELIMIT_ENABLED = False
        ISOLATED_TEST_DB = True
        ISOLATED_TEST_DB_ROOT = str(root_resolved)

    return IsolatedTestConfig, db_path


def create_isolated_test_app(tmp_path=None, *, name="test.db"):
    # prevent dotenv from influencing config loading surprises during tests
    os.environ.setdefault("FLASK_SKIP_DOTENV", "1")
    os.environ.setdefault("SNPRO_PYTEST_ACTIVE", "1")
    from app import create_app
    from extensions import db, limiter

    cfg, db_path = make_isolated_test_config(tmp_path, name=name)
    app = create_app(config_class=cfg)
    app.config["TESTING"] = True
    app.config["WTF_CSRF_ENABLED"] = False
    app.config["RATELIMIT_ENABLED"] = False
    limiter.enabled = False

    # verify bound engine is the isolated sqlite DB
    with app.app_context():
        engine_name = db.engine.url.get_backend_name()
        db_file = db.engine.url.database
        if engine_name != "sqlite":
            raise RuntimeError("Isolated test app is not using SQLite")
        if not db_file or db_file == ":memory:":
            raise RuntimeError("Isolated test app must use a file-backed SQLite DB")
        resolved = Path(db_file).resolve()
        if not _is_under_root(resolved, Path(cfg.ISOLATED_TEST_DB_ROOT)):
            raise RuntimeError("Isolated test app is not using the expected temp DB path")
    return app, db, limiter, db_path
