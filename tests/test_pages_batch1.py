import pytest
from bs4 import BeautifulSoup
from tests.isolated_app import create_isolated_test_app
from extensions import db
import extensions
from models import User, Job

@pytest.fixture
def app(tmp_path):
    app, _db, limiter, _ = create_isolated_test_app(tmp_path, name='pages_batch1.db')
    app.config.update({
        "RATELIMIT_ENABLED": False,
        "CELERY_ALWAYS_EAGER": True,
        "CELERY_TASK_ALWAYS_EAGER": True,
        "CELERY_RESULT_BACKEND": "rpc://",
    })
    limiter.enabled = False

    if extensions.celery:
        extensions.celery.conf.update(
            task_always_eager=True,
            task_eager_propagates=True,
            result_backend="rpc://",
        )

    with app.app_context():
        db.create_all()
        user = User(username="e2e_user", email="e2e@example.com")
        user.set_password("password123")
        db.session.add(user)
        db.session.commit()
        yield app
        db.session.remove()
        db.drop_all()

@pytest.fixture
def client(app):
    return app.test_client()

@pytest.fixture
def auth_client(client, app):
    with app.app_context():
        user = User.query.filter_by(username="e2e_user").first()
        user_id = user.id

    with client.session_transaction() as sess:
        sess["_user_id"] = str(user_id)
        sess["_fresh"] = True
    return client

def test_pages_batch1_batch_assertions(client, auth_client, app):
    with app.app_context():
        user = User.query.filter_by(username="e2e_user").first()
        job = Job(user_id=user.id, tool="qr_code", status="success", progress=100, result_path="dummy.png")
        db.session.add(job)
        db.session.commit()
        job_id = job.id

    pages = [
        "/dashboard",
        "/tools/history",
        f"/tools/job/{job_id}",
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
        "/tools/video-speech-translator",
        "/tools/combine-pdf",
        "/tools/auto-edit-video"
    ]
    for page in pages:
        res = auth_client.get(page)
        assert res.status_code == 200, f"Page {page} failed with {res.status_code}"

        csp = res.headers.get("Content-Security-Policy", "")
        nonce = ""
        if "nonce-" in csp:
            import re
            m = re.search(r"nonce-([a-zA-Z0-9]+)", csp)
            if m:
                nonce = m.group(1)

        html = res.get_data(as_text=True)
        soup = BeautifulSoup(html, "html.parser")

        # Check inline scripts carry CSP nonce
        for script in soup.find_all("script"):
            if not script.get("src"):
                assert script.has_attr("nonce")
                if nonce:
                    assert script.get("nonce") == nonce

        # Check static links carry ?v=
        for link in soup.find_all("link", rel="stylesheet"):
            href = link.get("href", "")
            if "/static/" in href:
                assert "?v=" in href

    # Specific checks for job page
    res = auth_client.get(f"/tools/job/{job_id}")
    soup = BeautifulSoup(res.get_data(as_text=True), "html.parser")
    assert soup.find(id="jobStatusRoot")
    assert soup.find(id="jobStatusRoot").has_attr("data-job-id")
    assert soup.find(id="jobRetryBtn")
    assert soup.find(id="jobDownloadWrap")
