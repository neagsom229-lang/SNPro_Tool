import os
import json
import sys
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from app import create_app
import extensions

def generate():
    os.makedirs("tests/snapshots", exist_ok=True)
    app = create_app()
    with app.app_context():
        url_map_data = []
        for rule in app.url_map.iter_rules():
            url_map_data.append({
                "rule": rule.rule,
                "methods": sorted(list(rule.methods - {"HEAD", "OPTIONS"})),
                "endpoint": rule.endpoint
            })
        url_map_data.sort(key=lambda x: (x["rule"], x["endpoint"]))
        with open("tests/snapshots/url_map.json", "w", encoding="utf-8") as f:
            json.dump(url_map_data, f, indent=2)

        celery = extensions.celery
        tasks = sorted(list(celery.tasks.keys()))
        with open("tests/snapshots/celery_tasks.json", "w", encoding="utf-8") as f:
            json.dump(tasks, f, indent=2)

        beat_schedule = {}
        if celery.conf.beat_schedule:
            for k, v in celery.conf.beat_schedule.items():
                beat_schedule[k] = {
                    "task": v.get("task"),
                    "schedule": str(v.get("schedule"))
                }
        with open("tests/snapshots/beat_schedule.json", "w", encoding="utf-8") as f:
            json.dump(beat_schedule, f, indent=2)

    print("Snapshots generated successfully in tests/snapshots/")

if __name__ == "__main__":
    generate()
