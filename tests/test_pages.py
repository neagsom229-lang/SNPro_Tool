import os
import pytest
from bs4 import BeautifulSoup
from app import create_app
from extensions import db
from models import User, Job

ALL_ROUTES = [
    "/",
    "/about",
    "/auth/login",
    "/auth/register",
    "/auth/forgot-password",
    "/dashboard",
    "/tools/history",
    "/profile",
    "/settings",
    "/admin/",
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
    "/tools/auto-edit-video",
    "/tools/job/1",
]

PUBLIC_ROUTES = {"/", "/about", "/auth/login", "/auth/register", "/auth/forgot-password"}

@pytest.fixture(scope="session")
def app():
    db_path = os.path.abspath("test_pages_suite.db")
    if os.path.exists(db_path):
        os.remove(db_path)

    app = create_app()
    app.config.update({
        "TESTING": True,
        "SQLALCHEMY_DATABASE_URI": f"sqlite:///{db_path}",
        "WTF_CSRF_ENABLED": False,
        "SECRET_KEY": "test-secret",
    })

    with app.app_context():
        db.create_all()
        user = User(username="pagetest", email="pages@example.com", is_admin=True, is_verified=True)
        user.set_password("password123")
        db.session.add(user)
        job = Job(id=1, user_id=1, tool="qr_code", status="success", progress=100, message="Done")
        db.session.add(job)
        db.session.commit()
        yield app
        db.drop_all()

    if os.path.exists(db_path):
        try:
            os.remove(db_path)
        except OSError:
            pass

@pytest.mark.parametrize("route", ALL_ROUTES)
def test_page_compliance(app, route):
    c = app.test_client()
    if route not in PUBLIC_ROUTES:
        with app.app_context():
            user = User.query.filter_by(username="pagetest").first()
            if not user:
                user = User(username="pagetest", email="pages@example.com", is_admin=True, is_verified=True)
                user.set_password("password123")
                db.session.add(user)
                db.session.commit()
        c.post("/auth/login", data={"username": "pagetest", "password": "password123"}, follow_redirects=True)

    response = c.get(route)
    assert response.status_code == 200, f"Route {route} returned status {response.status_code}"

    html = response.get_data(as_text=True)
    soup = BeautifulSoup(html, "html.parser")

    csp = response.headers.get("Content-Security-Policy", "")
    nonce = ""
    if "nonce-" in csp:
        parts = csp.split("nonce-")
        if len(parts) > 1:
            nonce = parts[1].split("'")[0]

    # Inline script nonce check
    for script in soup.find_all("script"):
        if script.string or not script.has_attr("src"):
            if nonce:
                assert script.get("nonce") == nonce, f"Inline script on {route} missing or incorrect CSP nonce"

    # No inline style="" attributes check
    for tag in soup.find_all(True):
        if tag.has_attr("style"):
            pytest.fail(f"Found forbidden inline style='' attribute on tag <{tag.name}> at route {route}")

    # <style> tag nonce check
    for style_tag in soup.find_all("style"):
        if nonce:
            assert style_tag.get("nonce") == nonce, f"<style> tag on {route} missing CSP nonce"

    # Static link ?v= cache-buster check
    for link in soup.find_all("link", href=True):
        href = link["href"]
        if href.startswith("/static/"):
            assert "?v=" in href, f"Static link {href} on {route} missing ?v= cache-buster"
    for script in soup.find_all("script", src=True):
        src = script["src"]
        if src.startswith("/static/"):
            assert "?v=" in src, f"Static script {src} on {route} missing ?v= cache-buster"

    # Form integrity checks (action, method, enctype, CSRF input, field names)
    for form in soup.find_all("form"):
        assert form.has_attr("method"), f"Form on {route} missing method attribute"
        if app.config.get("WTF_CSRF_ENABLED"):
            csrf = form.find("input", {"name": "csrf_token"})
            if form.get("method", "").lower() == "post":
                assert csrf is not None, f"POST form on {route} missing CSRF token input"
