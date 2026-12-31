
import pytest

from app import create_app
from extensions import db, limiter
from models import User


@pytest.fixture()
def app(tmp_path):
    db_path = tmp_path / "google_oauth.db"
    app = create_app()
    app.config.update(
        TESTING=True,
        WTF_CSRF_ENABLED=False,
        SQLALCHEMY_DATABASE_URI=f"sqlite:///{db_path}",
        RATELIMIT_ENABLED=False,
        SUPABASE_URL="https://example-project.supabase.co",
        SUPABASE_ANON_KEY="test-anon-key",
        SERVER_NAME="localhost",
    )
    limiter.enabled = False
    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()
    limiter.enabled = True


@pytest.fixture()
def client(app):
    return app.test_client()


def test_login_page_shows_google_button(client):
    resp = client.get("/auth/login")
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert "Sign in with Google" in html
    assert "/auth/google" in html


def test_register_page_shows_google_button(client):
    resp = client.get("/auth/register")
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert "Continue with Google" in html
    assert "/auth/google" in html


def test_google_login_redirects_to_supabase_authorize(client, app):
    resp = client.get("/auth/google?next=/dashboard")
    assert resp.status_code == 302
    loc = resp.headers["Location"]
    assert loc.startswith("https://example-project.supabase.co/auth/v1/authorize?")
    assert "provider=google" in loc
    assert "code_challenge=" in loc
    assert "code_challenge_method=S256" in loc
    assert "redirect_to=http%3A%2F%2Flocalhost%2Fauth%2Fgoogle%2Fcallback" in loc
    with client.session_transaction() as sess:
        assert sess.get("google_oauth_code_verifier")
        assert sess.get("google_oauth_next") == "/dashboard"


def test_google_login_unconfigured_redirects_to_login(tmp_path):
    app = create_app()
    app.config.update(
        TESTING=True,
        WTF_CSRF_ENABLED=False,
        SQLALCHEMY_DATABASE_URI=f"sqlite:///{tmp_path / 'noauth.db'}",
        RATELIMIT_ENABLED=False,
        SUPABASE_URL="",
        SUPABASE_ANON_KEY="",
        SERVER_NAME="localhost",
    )
    limiter.enabled = False
    with app.app_context():
        db.create_all()
        c = app.test_client()
        resp = c.get("/auth/google", follow_redirects=False)
        assert resp.status_code == 302
        assert "/auth/login" in resp.headers["Location"]
        db.session.remove()
        db.drop_all()
    limiter.enabled = True


def test_google_callback_creates_and_logs_in_user(client, app, monkeypatch):
    class FakeResp:
        status_code = 200

        def json(self):
            return {
                "access_token": "token",
                "user": {
                    "email": "newuser@example.com",
                    "user_metadata": {"full_name": "New User"},
                },
            }

    def fake_post(url, json=None, headers=None, timeout=None):
        assert url == "https://example-project.supabase.co/auth/v1/token?grant_type=pkce"
        assert json["auth_code"] == "abc123"
        assert json["code_verifier"] == "verifier-123"
        assert headers["apikey"] == "test-anon-key"
        return FakeResp()

    monkeypatch.setattr("app.auth.routes.requests.post", fake_post)

    with client.session_transaction() as sess:
        sess["google_oauth_code_verifier"] = "verifier-123"
        sess["google_oauth_next"] = "/dashboard"

    resp = client.get("/auth/google/callback?code=abc123", follow_redirects=False)
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/dashboard")

    with app.app_context():
        user = User.query.filter_by(email="newuser@example.com").first()
        assert user is not None
        assert user.is_verified is True
        assert user.full_name == "New User"
        assert user.username  # generated

    # Session should be logged in.
    with client.session_transaction() as sess:
        assert sess.get("_user_id")


def test_google_callback_links_existing_user_and_verifies(client, app, monkeypatch):
    with app.app_context():
        u = User(username="existing", email="exist@example.com", is_verified=False)
        u.set_password("password123")
        db.session.add(u)
        db.session.commit()
        user_id = u.id

    class FakeResp:
        status_code = 200

        def json(self):
            return {"user": {"email": "exist@example.com", "user_metadata": {}}}

    monkeypatch.setattr("app.auth.routes.requests.post", lambda *a, **k: FakeResp())

    with client.session_transaction() as sess:
        sess["google_oauth_code_verifier"] = "verifier-xyz"

    resp = client.get("/auth/google/callback?code=abc", follow_redirects=False)
    assert resp.status_code == 302
    assert "/dashboard" in resp.headers["Location"]

    with app.app_context():
        user = db.session.get(User, user_id)
        assert user.is_verified is True


def test_google_callback_rejects_missing_code(client):
    resp = client.get("/auth/google/callback", follow_redirects=False)
    assert resp.status_code == 302
    assert "/auth/login" in resp.headers["Location"]


def test_google_callback_rejects_missing_verifier(client):
    resp = client.get("/auth/google/callback?code=abc", follow_redirects=False)
    assert resp.status_code == 302
    assert "/auth/login" in resp.headers["Location"]


def test_google_callback_handles_exchange_failure(client, monkeypatch):
    class FakeResp:
        status_code = 400

        def json(self):
            return {"error": "bad"}

    monkeypatch.setattr("app.auth.routes.requests.post", lambda *a, **k: FakeResp())
    with client.session_transaction() as sess:
        sess["google_oauth_code_verifier"] = "verifier-123"

    resp = client.get("/auth/google/callback?code=abc123", follow_redirects=False)
    assert resp.status_code == 302
    assert "/auth/login" in resp.headers["Location"]
