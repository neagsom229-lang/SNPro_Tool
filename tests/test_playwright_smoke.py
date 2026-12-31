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
    s.bind(('', 0))
    port = s.getsockname()[1]
    s.close()
    return port

@pytest.fixture(scope="session")
def live_server():
    port = get_free_port()
    db_path = os.path.abspath("test_playwright.db")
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
        user = User.query.filter_by(username="smoketest").first()
        if not user:
            user = User(username="smoketest", email="smoke@example.com", is_admin=True, is_verified=True)
            user.set_password("password123")
            db.session.add(user)
        else:
            user.is_verified = True
        
        job = Job.query.filter_by(id=1).first()
        if not job:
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

@pytest.fixture
def monitor_page(page):
    errors = []
    
    page.on("console", lambda msg: errors.append(f"Console {msg.type}: {msg.text}") if msg.type == "error" else None)
    page.on("pageerror", lambda err: errors.append(f"PageError: {err}"))
    
    page.add_init_script("""
        document.addEventListener('securitypolicyviolation', (e) => {
            window.__csp_violations = window.__csp_violations || [];
            window.__csp_violations.push(e.violatedDirective + ':' + e.blockedURI);
        });
    """)

    yield page

    try:
        violations = page.evaluate("window.__csp_violations || []")
        if violations:
            errors.append(f"CSP Violations: {violations}")
    except Exception:
        pass

    if errors:
        pytest.fail("Errors detected during page navigation:\n" + "\n".join(errors))

def test_smoke_flow_and_tools(live_server, monitor_page):
    page = monitor_page
    base_url = live_server

    # 1. Open Landing Page (/)
    page.goto(base_url + "/")
    assert page.locator("#hero3DContainer, .hero-3d-box, .hero-3d-fallback").count() > 0, "Hero container or fallback must exist on /"

    # 2. Login
    page.goto(base_url + "/auth/login")
    page.fill("input[name='username']", "smoketest")
    page.fill("input[name='password']", "password123")
    page.click("input[type='submit']")
    time.sleep(2)
    page.wait_for_url("**/dashboard")

    # 3. Main pages
    pages = [
        "/dashboard",
        "/tools/history",
        "/profile",
        "/settings",
        "/admin/",
        "/about"
    ]
    for p in pages:
        resp = page.goto(base_url + p)
        assert resp.status < 400, f"Page {p} returned status {resp.status}"

    # 4. All 16 Tool pages
    tools = [
        "/tools/video-downloader",
        "/tools/speech-to-text",
        "/tools/video-to-frames",
        "/tools/pdf-to-word",
        "/tools/images-to-video",
        "/tools/qr-code",
        "/tools/text-to-speech",
        "/tools/background-remover",
        "/tools/background-replacer",
        "/tools/photo-repair",
        "/tools/audio-remover",
        "/tools/video-enhancer",
        "/tools/speech-translator",
        "/tools/combine-pdf",
        "/tools/video-speech-translator",
        "/tools/auto-edit-video"
    ]
    for tool_url in tools:
        resp = page.goto(base_url + tool_url)
        assert resp.status < 400, f"Tool page {tool_url} returned status {resp.status}"

    # 5. Job status page and EventSource check
    resp = page.goto(base_url + "/tools/job/1")
    assert resp.status < 400
    job_id = page.locator("#jobStatusRoot").get_attribute("data-job-id")
    assert job_id == "1"

    # 6. Capture screenshots for review
    os.makedirs("qa-screenshots", exist_ok=True)
    all_targets = ["/"] + pages + tools
    for route in all_targets:
        name = route.strip("/").replace("/", "_") or "landing"
        for width in [1280, 375]:
            page.set_viewport_size({"width": width, "height": 800})
            for theme in ["light", "dark"]:
                try:
                    # Persist the theme BEFORE navigating: setting data-theme on
                    # the current document was undone by the reload, so the
                    # "dark" screenshots were captured in light mode.
                    page.evaluate(f"localStorage.setItem('snpro-theme', '{theme}')")
                    page.goto(base_url + route, wait_until="networkidle")
                    page.screenshot(path=f"qa-screenshots/{name}_{width}px_{theme}.png")
                except Exception:
                    pass
