import io
import os
import re
import pytest
from tests.isolated_app import create_isolated_test_app
from extensions import db
from models import User, Job

@pytest.fixture
def app(tmp_path):
    app, _db, _limiter, _ = create_isolated_test_app(tmp_path, name='input_validation.db')
    app.config.update({
        "RATELIMIT_ENABLED": False,
        "CELERY_ALWAYS_EAGER": True,
    })
    with app.app_context():
        db.create_all()
        user = User(username="val_user", email="val@example.com", is_verified=True)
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
        user = User.query.filter_by(username="val_user").first()
        user_id = user.id
    with client.session_transaction() as sess:
        sess["_user_id"] = str(user_id)
        sess["_fresh"] = True
    return client
def test_upload_zero_byte(app, auth_client):
    storage_root = app.config["STORAGE_ROOT"]
    os.makedirs(storage_root, exist_ok=True)
    before_files = set(os.listdir(storage_root))

    data = {"pdf": (io.BytesIO(b""), "test.pdf")}
    res = auth_client.post("/tools/pdf-to-word", data=data, content_type="multipart/form-data", follow_redirects=True)
    assert res.status_code == 200
    html = res.get_data(as_text=True).lower()
    assert "uploaded file is empty (0 bytes)." in html

    with app.app_context():
        assert Job.query.count() == 0
        after_files = set(os.listdir(storage_root))
        assert after_files == before_files, "Zero-byte upload left files behind in storage root"

def test_upload_wrong_type(app, auth_client):
    storage_root = app.config["STORAGE_ROOT"]
    os.makedirs(storage_root, exist_ok=True)
    before_files = set(os.listdir(storage_root))

    data = {"pdf": (io.BytesIO(b"some fake content"), "test.txt")}
    res = auth_client.post("/tools/pdf-to-word", data=data, content_type="multipart/form-data", follow_redirects=True)
    assert res.status_code == 200
    html = res.get_data(as_text=True).lower()
    assert "invalid file extension '.txt'" in html or "allowed" in html

    with app.app_context():
        assert Job.query.count() == 0
        after_files = set(os.listdir(storage_root))
        assert after_files == before_files, "Wrong type upload left files behind in storage root"

def test_upload_double_extension(app, auth_client):
    storage_root = app.config["STORAGE_ROOT"]
    os.makedirs(storage_root, exist_ok=True)
    before_files = set(os.listdir(storage_root))

    data = {"pdf": (io.BytesIO(b"%PDF-1.4 ..."), "malicious.php.pdf")}
    res = auth_client.post("/tools/pdf-to-word", data=data, content_type="multipart/form-data", follow_redirects=True)
    assert res.status_code == 200
    html = res.get_data(as_text=True).lower()
    assert "suspicious double extension detected." in html

    with app.app_context():
        assert Job.query.count() == 0
        after_files = set(os.listdir(storage_root))
        assert after_files == before_files, "Double extension upload left files behind in storage root"

def test_upload_path_traversal(app, auth_client):
    storage_root = app.config["STORAGE_ROOT"]
    os.makedirs(storage_root, exist_ok=True)
    before_files = set(os.listdir(storage_root))

    data = {"pdf": (io.BytesIO(b"%PDF-1.4 ..."), "../../etc/passwd.pdf")}
    res = auth_client.post("/tools/pdf-to-word", data=data, content_type="multipart/form-data", follow_redirects=True)
    assert res.status_code == 200
    html = res.get_data(as_text=True).lower()
    assert "invalid file path." in html

    with app.app_context():
        assert Job.query.count() == 0
        after_files = set(os.listdir(storage_root))
        assert after_files == before_files, "Path traversal upload left files behind in storage root"

def test_csp_nonce_and_directives(client):
    res = client.get("/")
    assert res.status_code == 200
    csp = res.headers.get("Content-Security-Policy", "")
    m = re.search(r"nonce-([a-zA-Z0-9]+)", csp)
    assert m, "CSP header missing nonce"
    nonce = m.group(1)

    assert f"script-src 'self' 'nonce-{nonce}'" in csp
    assert f"style-src 'self' 'nonce-{nonce}'" in csp
    assert "unsafe-inline" not in csp
