import pytest
from extensions import db
from models import User
from tests.isolated_app import create_isolated_test_app


@pytest.fixture
def app(tmp_path):
    app, _db, _limiter, _ = create_isolated_test_app(tmp_path, name="i18n.db")
    app.config.update({
        "WTF_CSRF_ENABLED": False,
        "SERVER_NAME": "localhost",
    })
    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


def _make_user(app, username="languser", email="lang@example.com", password="password123", preferred_language="en"):
    with app.app_context():
        user = User(username=username, email=email, preferred_language=preferred_language)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        return user.id


def test_switch_language_sets_cookie_and_session(client):
    res = client.post("/set-language", data={"lang": "km", "next": "/search"}, follow_redirects=False)
    assert res.status_code in (302, 303)
    assert res.headers["Location"].endswith("/search")
    # cookie should be set
    set_cookie = "; ".join(res.headers.getlist("Set-Cookie"))
    assert "lang=km" in set_cookie

    # subsequent page should render in Khmer (lang attribute)
    page = client.get("/search")
    assert page.status_code == 200
    html = page.data.decode("utf-8")
    assert 'lang="km"' in html


def test_switch_language_rejects_external_redirect(client):
    res = client.post("/set-language", data={"lang": "km", "next": "https://evil.example/phish"}, follow_redirects=False)
    assert res.status_code in (302, 303)
    loc = res.headers["Location"]
    assert "evil.example" not in loc
    # should fall back to local page
    assert loc.startswith("/") or loc.startswith("http://localhost/")


def test_language_persists_for_logged_in_user(app, client):
    user_id = _make_user(app, preferred_language="en")
    # login
    with client.session_transaction() as sess:
        sess["_user_id"] = str(user_id)
        sess["_fresh"] = True

    res = client.post("/set-language", data={"lang": "km", "next": "/settings"}, follow_redirects=False)
    assert res.status_code in (302, 303)

    with app.app_context():
        user = db.session.get(User, user_id)
        assert user.preferred_language == "km"

    # new client simulates fresh session but same user preference from DB
    client2 = app.test_client()
    with client2.session_transaction() as sess:
        sess["_user_id"] = str(user_id)
        sess["_fresh"] = True
    page = client2.get("/settings")
    html = page.data.decode("utf-8")
    assert 'lang="km"' in html


def test_html_lang_attribute_english_default(client):
    res = client.get("/auth/login")
    assert res.status_code == 200
    html = res.data.decode("utf-8")
    assert 'lang="en"' in html
