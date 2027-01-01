import pytest
from tests.isolated_app import create_isolated_test_app
from extensions import db
from models import User, Job


@pytest.fixture
def app(tmp_path):
    flask_app, db, limiter, _db_path = create_isolated_test_app(tmp_path, name='v3sec.db')
    with flask_app.app_context():
        db.create_all()
    yield flask_app
    with flask_app.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


def _make_user(username, email, admin=False):
    u = User(username=username, email=email, is_admin=admin)
    u.set_password("pass12345")
    return u


def _login(client, user_id):
    with client.session_transaction() as s:
        s["_user_id"] = str(user_id)
        s["_fresh"] = True


def _seed_two_users_and_job(app):
    with app.app_context():
        u1 = _make_user("alice", "alice@example.com")
        u2 = _make_user("bob", "bob@example.com")
        db.session.add_all([u1, u2])
        db.session.commit()
        job = Job(user_id=u2.id, tool="qr_code", status="success", input_label="bob-private", result_path="users/2/outputs/qr_code/1/out.png")
        db.session.add(job)
        db.session.commit()
        return u1.id, u2.id, job.id


def test_command_search_requires_auth(client):
    r = client.get("/api/command-search?q=test")
    assert r.status_code in (302, 401)
    assert "/auth/login" in (r.headers.get("Location") or "")


def test_active_jobs_requires_auth(client):
    r = client.get("/tools/active")
    assert r.status_code in (302, 401)
    assert "/auth/login" in (r.headers.get("Location") or "")


def test_command_search_is_user_scoped_and_limits_results(app, client):
    with app.app_context():
        u1 = _make_user("alice_s", "alice_s@example.com")
        u2 = _make_user("bob_s", "bob_s@example.com")
        db.session.add_all([u1, u2])
        db.session.commit()
        db.session.add_all([
            Job(user_id=u1.id, tool="qr_code", status="success", input_label="alice-secret"),
            Job(user_id=u2.id, tool="qr_code", status="failure", input_label="bob-secret"),
        ])
        db.session.commit()
        u1_id = u1.id

    _login(client, u1_id)
    r = client.get("/api/command-search?q=secret")
    assert r.status_code == 200
    data = r.get_json()
    assert "items" in data
    blob = str(data["items"])
    assert "alice-secret" in blob
    assert "bob-secret" not in blob

    r2 = client.get("/api/command-search?q=" + ("a" * 500))
    assert r2.status_code == 200
    assert isinstance(r2.get_json().get("items"), list)


def test_active_jobs_is_user_scoped(app, client):
    with app.app_context():
        u1 = _make_user("alice2", "alice2@example.com")
        u2 = _make_user("bob2", "bob2@example.com")
        db.session.add_all([u1, u2])
        db.session.commit()
        db.session.add_all([
            Job(user_id=u1.id, tool="qr_code", status="failure", input_label="alice-fail"),
            Job(user_id=u2.id, tool="qr_code", status="failure", input_label="bob-fail"),
        ])
        db.session.commit()
        u1_id = u1.id

    _login(client, u1_id)
    r = client.get("/tools/active?status=all")
    assert r.status_code == 200
    body = r.data.decode("utf-8", errors="ignore")
    assert "alice-fail" in body
    assert "bob-fail" not in body


def test_command_search_hides_admin_pages_for_regular_user(app, client):
    with app.app_context():
        u1 = _make_user("alice3", "alice3@example.com", admin=False)
        db.session.add(u1)
        db.session.commit()
        u1_id = u1.id

    _login(client, u1_id)
    r = client.get("/api/command-search?q=admin")
    assert r.status_code == 200
    items = r.get_json()["items"]
    kinds = {i.get("kind") for i in items}
    labels = " ".join(i.get("label", "") for i in items).lower()
    assert "Admin" not in kinds
    assert "system info" not in labels


def test_job_endpoints_are_user_scoped(app, client):
    u1_id, _u2_id, job_id = _seed_two_users_and_job(app)
    _login(client, u1_id)

    endpoints = [
        ("get", f"/tools/job/{job_id}"),
        ("get", f"/tools/job/{job_id}/status.json"),
        ("get", f"/tools/job/{job_id}/download"),
        ("get", f"/tools/job/{job_id}/preview"),
        ("post", f"/tools/job/{job_id}/cancel"),
        ("post", f"/tools/job/{job_id}/delete"),
    ]
    for method, url in endpoints:
        r = client.post(url) if method == "post" else client.get(url)
        assert r.status_code == 403, (method, url, r.status_code)
        body = r.data.decode("utf-8", errors="ignore")
        assert "bob-private" not in body
        assert "out.png" not in body


def test_job_endpoints_require_auth(app, client):
    _u1_id, _u2_id, job_id = _seed_two_users_and_job(app)
    r = client.get(f"/tools/job/{job_id}")
    assert r.status_code in (302, 401)
    assert "/auth/login" in (r.headers.get("Location") or "")
