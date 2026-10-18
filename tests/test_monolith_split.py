import json
import pytest
from app import create_app
import extensions

@pytest.fixture
def app():
    app = create_app()
    app.config["TESTING"] = True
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
        assert current_url_map == expected_url_map, "URL map differs from snapshot parity"

        current_tasks = sorted(list(extensions.celery.tasks.keys()))
        with open("tests/snapshots/celery_tasks.json", "r", encoding="utf-8") as f:
            expected_tasks = json.load(f)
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
