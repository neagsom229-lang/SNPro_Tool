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
    # The hero container id is kept for continuity/QA, but it now hosts the
    # lightweight CSS/SVG tool constellation instead of a WebGL scene.
    assert 'id="hero3DContainer"' in html
    assert 'class="constellation"' in html
    # Performance budget guard: the three.js bundle must NOT be loaded on the
    # landing page anymore (it was 137 KB gzip + a full WebGL scene).
    assert 'hero.bundle.min.js' not in html
    assert 'js/3d/hero.js' not in html

    css_res = client.get("/static/css/components.css")
    assert css_res.status_code == 200
    assert "hero-3d-box" in css_res.get_data(as_text=True)
