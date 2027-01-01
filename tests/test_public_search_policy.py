from tests.isolated_app import create_isolated_test_app
from extensions import db
from models import User


def test_search_is_public_catalog_only(tmp_path):
    app, _db, limiter, _ = create_isolated_test_app(tmp_path, name="search.db")
    app.config.update({"WTF_CSRF_ENABLED": False, "RATELIMIT_ENABLED": False})
    limiter.enabled = False
    with app.app_context():
        db.create_all()
        u = User(username="secretuser", email="secret@example.com", is_verified=True)
        u.set_password("Password123!")
        db.session.add(u)
        db.session.commit()
    c = app.test_client()
    r = c.get("/search")
    assert r.status_code == 200
    body = r.get_data(as_text=True)
    assert "QR Code Generator" in body
    assert "secretuser" not in body
    assert "secret@example.com" not in body
    # tool destination remains protected
    r2 = c.get("/tools/qr-code", follow_redirects=False)
    assert r2.status_code in (302, 401)
    assert "/auth/login" in (r2.headers.get("Location") or "")
