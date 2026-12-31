import subprocess

def test_no_untracked_files_left_behind():
    res = subprocess.run(["git", "status", "--porcelain"], capture_output=True, text=True)
    untracked = [line[3:] for line in res.stdout.splitlines() if line.startswith("??")]
    allowed_prefixes = ("bench_out", "bench_inputs", "instance", "venv", ".pytest_cache", ".ruff_cache", "logs", "storage", "tests/fixtures", ".vscode", "docs", "app/static/js/history-live.js", "tests/test_v2_regressions.py", "tests/test_google_oauth.py")
    bad = [u for u in untracked if not any(u.startswith(p) for p in allowed_prefixes)]
    assert not bad, f"Found untracked files outside allowed dirs: {bad}"
