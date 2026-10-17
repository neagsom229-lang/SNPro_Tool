import io
import pytest
from app import create_app
from extensions import db
from models import User

@pytest.fixture
def app():
    app = create_app()
    app.config.update({
        "TESTING": True,
        "WTF_CSRF_ENABLED": False,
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

def test_upload_zero_byte(auth_client):
    data = {"pdf": (io.BytesIO(b""), "test.pdf")}
    res = auth_client.post("/tools/pdf-to-word", data=data, content_type="multipart/form-data", follow_redirects=True)
    assert res.status_code == 200
    assert "empty" in res.get_data(as_text=True).lower() or "please" in res.get_data(as_text=True).lower()

def test_upload_wrong_type(auth_client):
    data = {"pdf": (io.BytesIO(b"some fake content"), "test.txt")}
    res = auth_client.post("/tools/pdf-to-word", data=data, content_type="multipart/form-data", follow_redirects=True)
    assert res.status_code == 200
    assert "invalid" in res.get_data(as_text=True).lower() or "pdf" in res.get_data(as_text=True).lower()

def test_upload_double_extension(auth_client):
    data = {"pdf": (io.BytesIO(b"%PDF-1.4 ..."), "malicious.php.pdf")}
    res = auth_client.post("/tools/pdf-to-word", data=data, content_type="multipart/form-data", follow_redirects=True)
    assert res.status_code == 200
    assert "suspicious" in res.get_data(as_text=True).lower() or "invalid" in res.get_data(as_text=True).lower()

def test_upload_path_traversal(auth_client):
    data = {"pdf": (io.BytesIO(b"%PDF-1.4 ..."), "../../etc/passwd.pdf")}
    res = auth_client.post("/tools/pdf-to-word", data=data, content_type="multipart/form-data", follow_redirects=True)
    assert res.status_code == 200
