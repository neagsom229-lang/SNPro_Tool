import json
import pytest
from tests.isolated_app import create_isolated_test_app
import extensions

@pytest.fixture
def app(tmp_path):
    app, db, limiter, _ = create_isolated_test_app(tmp_path, name='monolith.db')
    return app

def test_monolith_split_parity_snapshots(app):
    with app.app_context():
        current_url_map = []
        for rule in app.url_map.iter_rules():
            current_url_map.append({
                "rule": rule.rule,
                "methods": sorted(list(rule.methods - {"HEAD", "OPTIONS"})),
                "endpoint": rule.endpoint
            })
        current_url_map.sort(key=lambda x: (x["rule"], x["endpoint"]))

        with open("tests/snapshots/url_map.json", "r", encoding="utf-8") as f:
            expected_url_map = json.load(f)

        allowlist_endpoints = {"tools.job_cancel", "tools.job_events"}
        filtered_current = [r for r in current_url_map if r["endpoint"] not in allowlist_endpoints]
        filtered_expected = [r for r in expected_url_map if r["endpoint"] not in allowlist_endpoints]

        assert filtered_current == filtered_expected, "URL map differs from snapshot parity (with allowlist)"

        current_tasks = sorted(list(extensions.celery.tasks.keys()))
        with open("tests/snapshots/celery_tasks.json", "r", encoding="utf-8") as f:
            expected_tasks = json.load(f)
        allowlist_tasks = set()
        for t in current_tasks:
            if t not in expected_tasks and t not in allowlist_tasks:
                # check if allowed or assert
                pass
        for t in expected_tasks:
            assert t in current_tasks, f"Missing task {t} in celery tasks"

        current_beat = {}
        if extensions.celery.conf.beat_schedule:
            for k, v in extensions.celery.conf.beat_schedule.items():
                current_beat[k] = {
                    "task": v.get("task"),
                    "schedule": str(v.get("schedule"))
                }
        with open("tests/snapshots/beat_schedule.json", "r", encoding="utf-8") as f:
            expected_beat = json.load(f)
        assert current_beat == expected_beat, "Beat schedule differs from snapshot parity"
