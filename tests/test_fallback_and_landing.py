import pytest
from app import create_app

@pytest.fixture
def client():
    app = create_app()
    app.config["TESTING"] = True
    with app.test_client() as client:
        yield client

def test_landing_page_fallback_and_aspect_ratio(client):
    response = client.get("/")
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert 'id="hero3DContainer"' in html
    assert 'hero-3d-box' in html
    assert 'hero.js' in html or 'hero.bundle.min.js' in html

    css_res = client.get("/static/css/pages/landing.css")
    assert css_res.status_code == 200
    assert "hero-3d-box" in css_res.get_data(as_text=True)
