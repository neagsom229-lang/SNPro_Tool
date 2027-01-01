import subprocess


def _git_untracked_set():
    res = subprocess.run(["git", "status", "--porcelain"], capture_output=True, text=True)
    if res.returncode != 0:
        return None
    return {line[3:] for line in res.stdout.splitlines() if line.startswith("??")}


def test_no_untracked_files_left_behind(git_untracked_baseline):
    """Fail only on NEW untracked files created during this test session.

    Pre-existing untracked files (intentional dirty V3 worktree/docs/evidence) are
    preserved as baseline; this still detects newly generated artifacts left behind.
    """
    current = _git_untracked_set()
    assert current is not None, "git status failed; cannot verify untracked-file hygiene"
    new_untracked = sorted(current - set(git_untracked_baseline))
    assert not new_untracked, (
        "Found NEW untracked files left behind (pre-existing baseline preserved): "
        f"{new_untracked}"
    )

def test_untracked_hygiene_detects_new_files_only(tmp_path):
    # Simulate an isolated repo with a pre-existing untracked file (baseline) and a newly created file.
    import subprocess, os
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init"], cwd=repo, check=True, capture_output=True, text=True)
    (repo / "tracked.txt").write_text("ok", encoding="utf-8")
    subprocess.run(["git", "add", "tracked.txt"], cwd=repo, check=True, capture_output=True, text=True)
    subprocess.run(["git", "-c", "user.email=t@example.com", "-c", "user.name=t", "commit", "-m", "init"], cwd=repo, check=True, capture_output=True, text=True)
    # pre-existing untracked file
    (repo / "preexisting.txt").write_text("keep", encoding="utf-8")
    res = subprocess.run(["git", "status", "--porcelain"], cwd=repo, capture_output=True, text=True, check=True)
    baseline = {line[3:] for line in res.stdout.splitlines() if line.startswith("??")}
    assert "preexisting.txt" in baseline
    # no new files => clean
    current = baseline.copy()
    assert sorted(current - baseline) == []
    # new artifact appears => detected
    (repo / "leaked.tmp").write_text("bad", encoding="utf-8")
    res2 = subprocess.run(["git", "status", "--porcelain"], cwd=repo, capture_output=True, text=True, check=True)
    current2 = {line[3:] for line in res2.stdout.splitlines() if line.startswith("??")}
    new = sorted(current2 - baseline)
    assert new == ["leaked.tmp"]
    # pre-existing file still present (not treated as leak)
    assert "preexisting.txt" in current2
