import pytest
from tests.isolated_app import create_isolated_test_app
from extensions import db
from models import User, Job


@pytest.fixture
def app(tmp_path):
    app, _db, limiter, _ = create_isolated_test_app(tmp_path, name="adminsec.db")
    app.config.update({"WTF_CSRF_ENABLED": False, "RATELIMIT_ENABLED": False})
    limiter.enabled = False
    with app.app_context():
        db.create_all()
        admin = User(username="admin1", email="admin1@example.com", is_verified=True, is_admin=True)
        admin.set_password("Password123!")
        u1 = User(username="user1", email="user1@example.com", is_verified=True, is_admin=False)
        u1.set_password("Password123!")
        u2 = User(username="user2", email="user2@example.com", is_verified=True, is_admin=False)
        u2.set_password("Password123!")
        db.session.add_all([admin, u1, u2])
        db.session.commit()
        db.session.add(Job(user_id=u1.id, tool="qr_code", status="success", progress=100, input_label="u1.txt"))
        db.session.add(Job(user_id=u2.id, tool="qr_code", status="failure", progress=100, input_label="u2.txt"))
        db.session.commit()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


def login(client, user_id):
    with client.session_transaction() as sess:
        sess["_user_id"] = str(user_id)
        sess["_fresh"] = True


def ids(app):
    with app.app_context():
        return {u.username: u.id for u in User.query.all()}


ADMIN_GET = ["/admin/", "/admin/users", "/admin/jobs", "/admin/system"]


def test_admin_routes_anonymous_redirect(app, client):
    for path in ADMIN_GET:
        r = client.get(path, follow_redirects=False)
        assert r.status_code == 302
        assert "/auth/login" in (r.headers.get("Location") or "")


def test_admin_routes_ordinary_user_forbidden(app, client):
    login(client, ids(app)["user1"])
    for path in ADMIN_GET:
        r = client.get(path)
        assert r.status_code == 403
        body = r.get_data(as_text=True)
        assert "admin1@example.com" not in body
        assert "u2.txt" not in body


def test_admin_routes_admin_allowed(app, client):
    login(client, ids(app)["admin1"])
    for path in ADMIN_GET:
        r = client.get(path)
        assert r.status_code == 200
    # data presence
    users = client.get("/admin/users").get_data(as_text=True)
    assert "user1@example.com" in users
    assert "password_hash" not in users
    assert "pbkdf2" not in users
    jobs = client.get("/admin/jobs").get_data(as_text=True)
    assert "u2.txt" in jobs


def test_admin_users_search_and_pagination(app, client):
    login(client, ids(app)["admin1"])
    r = client.get("/admin/users?q=user2")
    assert r.status_code == 200
    body = r.get_data(as_text=True)
    assert "user2@example.com" in body
    assert "user1@example.com" not in body
    r2 = client.get("/admin/users?page=999")
    assert r2.status_code == 200


def test_admin_jobs_filter(app, client):
    login(client, ids(app)["admin1"])
    r = client.get("/admin/jobs?status=failure")
    assert r.status_code == 200
    body = r.get_data(as_text=True)
    assert "u2.txt" in body
    assert "u1.txt" not in body


def test_toggle_admin_requires_admin_and_csrf(app, client):
    # CSRF disabled in this fixture; we verify authorization boundary only.
    target = ids(app)["user2"]
    # ordinary user cannot toggle
    login(client, ids(app)["user1"])
    r = client.post(f"/admin/users/{target}/toggle-admin", data={"confirm": "yes"}, follow_redirects=False)
    assert r.status_code == 403
    with app.app_context():
        u2 = User.query.filter_by(username="user2").first()
        assert u2.is_admin is False
    # anonymous cannot toggle
    anon = app.test_client()
    r = anon.post(f"/admin/users/{target}/toggle-admin", data={"confirm": "yes"}, follow_redirects=False)
    assert r.status_code in (302, 401, 403)


def test_toggle_admin_csrf_enforced_when_enabled(tmp_path):
    app, _db, limiter, _ = create_isolated_test_app(tmp_path / "csrf", name="admincsrf.db")
    app.config.update({"WTF_CSRF_ENABLED": True, "RATELIMIT_ENABLED": False})
    limiter.enabled = False
    with app.app_context():
        db.create_all()
        admin = User(username="admin1", email="a@example.com", is_verified=True, is_admin=True)
        admin.set_password("Password123!")
        u2 = User(username="user2", email="u2@example.com", is_verified=True, is_admin=False)
        u2.set_password("Password123!")
        db.session.add_all([admin, u2])
        db.session.commit()
        uid_admin = admin.id
        uid_u2 = u2.id
    c = app.test_client()
    with c.session_transaction() as sess:
        sess["_user_id"] = str(uid_admin)
        sess["_fresh"] = True
    # missing CSRF token
    r = c.post(f"/admin/users/{uid_u2}/toggle-admin", data={"confirm": "yes"})
    assert r.status_code == 400
    with app.app_context():
        assert db.session.get(User, uid_u2).is_admin is False
