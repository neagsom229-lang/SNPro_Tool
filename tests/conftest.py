import os
import subprocess

import pytest

# Mark pytest process early so app factory can fail closed against unsafe DB init.
os.environ.setdefault("SNPRO_PYTEST_ACTIVE", "1")


def _git_untracked():
    res = subprocess.run(["git", "status", "--porcelain"], capture_output=True, text=True)
    if res.returncode != 0:
        return None
    return {line[3:] for line in res.stdout.splitlines() if line.startswith("??")}


@pytest.fixture(scope="session")
def git_untracked_baseline():
    """Baseline of pre-existing untracked files; used to detect newly created artifacts."""
    return _git_untracked() or set()
