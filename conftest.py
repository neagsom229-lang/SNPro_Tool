import pytest
import shutil
import os
import tempfile
from pathlib import Path

# Per-module throwaway databases. Several test modules call create_app() and
# only then override SQLALCHEMY_DATABASE_URI - too late, because
# Flask-SQLAlchemy has already bound the engine. Without this, the suite could
# read (and db.drop_all()) the real instance/snpro.db, and modules sharing one
# file could collide (e.g. both seeding Job id=1). Each module gets its own DB.
_DB_ROOT = None
_ORIGINAL_URI = None


def pytest_configure(config):
    global _DB_ROOT, _ORIGINAL_URI
    from config import Config
    _ORIGINAL_URI = Config.SQLALCHEMY_DATABASE_URI
    _DB_ROOT = Path(tempfile.mkdtemp(prefix="snpro-test-db-"))
    config.addinivalue_line(
        "markers", "slow: marks tests as slow (deselect with '-m \"not slow\"')"
    )


def pytest_sessionfinish(session, exitstatus):
    from config import Config
    if _ORIGINAL_URI:
        Config.SQLALCHEMY_DATABASE_URI = _ORIGINAL_URI
    if _DB_ROOT:
        shutil.rmtree(_DB_ROOT, ignore_errors=True)

def pytest_addoption(parser):
    parser.addoption(
        "--require-ffmpeg",
        action="store_true",
        default=False,
        help="Fail tests instead of skipping if ffmpeg/ffprobe is missing"
    )

def pytest_runtest_setup(item):
    from config import Config
    module = getattr(item, "module", None)
    if _DB_ROOT and module:
        name = module.__name__.rsplit(".", 1)[-1]
        Config.SQLALCHEMY_DATABASE_URI = f"sqlite:///{(_DB_ROOT / (name + '.db')).as_posix()}"

    has_ffmpeg = shutil.which("ffmpeg") is not None and shutil.which("ffprobe") is not None
    require_ffmpeg = item.config.getoption("--require-ffmpeg") or os.environ.get("REQUIRE_FFMPEG") == "1"
    
    for mark in item.iter_markers():
        if mark.name == "skipif" and any("ffmpeg" in str(arg).lower() for arg in mark.args):
            if not has_ffmpeg:
                if require_ffmpeg:
                    pytest.fail("FFmpeg / ffprobe is missing but required by --require-ffmpeg / REQUIRE_FFMPEG=1")
