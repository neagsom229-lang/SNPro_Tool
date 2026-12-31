import json
import os
import socket
import threading
import time

import pytest

from app import create_app
from extensions import db, limiter
from models import User, Job


def get_free_port():
    s = socket.socket()
    s.bind(("", 0))
    port = s.getsockname()[1]
    s.close()
    return port


@pytest.fixture(scope="session")
def v2_server():
    port = get_free_port()
    db_path = os.path.abspath("test_v2_regressions.db")
    if os.path.exists(db_path):
        os.remove(db_path)

    app = create_app()
    app.config["TESTING"] = True
    app.config["WTF_CSRF_ENABLED"] = False
    app.config["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{db_path}"
    app.config["RATELIMIT_ENABLED"] = False
    limiter.enabled = False

    with app.app_context():
        db.create_all()
        user = User(username="smoketest", email="smoke@example.com", is_admin=True, is_verified=True)
        user.set_password("password123")
        db.session.add(user)
        db.session.commit()
        job = Job(id=1, user_id=1, tool="qr_code", status="pending", progress=0, message="Queued")
        db.session.add(job)
        db.session.commit()

    def run_server():
        app.run(host="127.0.0.1", port=port, debug=False, use_reloader=False)

    t = threading.Thread(target=run_server, daemon=True)
    t.start()
    time.sleep(1.5)
    yield f"http://127.0.0.1:{port}"

    if os.path.exists(db_path):
        try:
            os.remove(db_path)
        except OSError:
            pass


def login(page, base_url):
    page.goto(base_url + "/auth/login")
    page.fill("input[name='username']", "smoketest")
    page.fill("input[name='password']", "password123")
    page.click("input[type='submit']")
    page.wait_for_url("**/dashboard")


def test_combine_pdf_reorder_exports_original_indices(v2_server, page):
    login(page, v2_server)
    page.goto(v2_server + "/tools/combine-pdf", wait_until="networkidle")

    files = [
        {"name": "a.pdf", "mimeType": "application/pdf", "buffer": b"%PDF-1.4 a"},
        {"name": "b.pdf", "mimeType": "application/pdf", "buffer": b"%PDF-1.4 b"},
        {"name": "c.pdf", "mimeType": "application/pdf", "buffer": b"%PDF-1.4 c"},
    ]
    page.locator("#file-input").set_input_files(files)
    page.wait_for_selector(".dz-file-row")
    assert page.locator(".dz-file-row").count() == 3
    assert page.locator("#file-order-input").input_value() == "0,1,2"

    # Move the last row up: rows become a, c, b, so file_order must export
    # the original indices in the new order ("0,2,1").
    page.locator(".dz-file-row").nth(2).locator('button[aria-label^="Move"]').first.click()
    assert page.locator("#file-order-input").input_value() == "0,2,1"


def test_job_sse_statusless_frame_keeps_current_status(v2_server, page):
    login(page, v2_server)

    def frame(obj):
        return "data: " + json.dumps(obj) + "\n\n"

    def route_handler(route):
        seq = (
            frame({"status": "running", "progress": 35, "message": "Processing", "stage": "encode"})
            + frame({"status": "running", "progress": 35, "message": "Processing", "stage": "encode"})
            + frame({"message": "heartbeat"})
        )
        route.fulfill(status=200, content_type="text/event-stream", body=seq)

    page.route("**/tools/job/1/events", route_handler)
    page.goto(v2_server + "/tools/job/1", wait_until="domcontentloaded")

    # The status-less frame must not reset the UI back to "Queued".
    page.wait_for_function(
        "() => { var p = document.getElementById('jobStatusPill'); return p && p.textContent.trim() === 'Processing'; }",
        timeout=5000,
    )
    assert page.locator("#jobStateBanner strong").inner_text() == "Processing"
    assert "encode" in page.locator("#jobStage").inner_text()
