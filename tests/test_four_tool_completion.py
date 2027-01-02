
import json
import os
import sys
import subprocess
from pathlib import Path

import pytest

from tests.isolated_app import create_isolated_test_app


def _make_app(tmp_path):
    app, db, limiter, db_path = create_isolated_test_app(tmp_path, name="fourtools.db")
    app.config["WTF_CSRF_ENABLED"] = False
    from models import User
    with app.app_context():
        db.create_all()
        u = User(email="u@test.local", username="u1")
        u.set_password("pass12345")
        db.session.add(u)
        db.session.commit()
        uid = u.id
    return app, db, uid


def _login(client, uid):
    with client.session_transaction() as sess:
        sess["_user_id"] = str(uid)
        sess["_fresh"] = True


def _ffprobe(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration,format_name,size",
                        "-show_entries", "stream=codec_name,codec_type,sample_rate,channels",
                        "-of", "json", str(path)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def test_text_to_speech_local_sapi_creates_real_audio(tmp_path):
    app, db, uid = _make_app(tmp_path)
    client = app.test_client()
    _login(client, uid)
    resp = client.post("/tools/text-to-speech", data={
        "text": "Hello. This is a genuine offline text to speech test from SNPro.",
        "lang": "en", "tld": "com", "provider": "local_sapi"
    }, follow_redirects=False)
    assert resp.status_code == 302
    from models import Job
    with app.app_context():
        job = db.session.get(Job, 1)
        assert job is not None
        assert job.status == "success"
        expected_engine = "windows-sapi" if sys.platform == "win32" else "espeak-local"
        assert job.result_meta["engine_used"] == expected_engine
        full = Path(app.config["STORAGE_ROOT"]) / job.result_path
        assert full.exists()
        assert full.stat().st_size > 1000
    probe = _ffprobe(full)
    fmt = probe["format"]
    assert "mp3" in fmt["format_name"]
    assert float(fmt["duration"]) > 1.0
    streams = probe.get("streams", [])
    assert any(s.get("codec_type") == "audio" for s in streams)


def test_text_to_speech_rejects_empty_text(tmp_path):
    app, db, uid = _make_app(tmp_path)
    client = app.test_client()
    _login(client, uid)
    resp = client.post("/tools/text-to-speech", data={"text": "", "lang": "en", "tld": "com", "provider": "local_sapi"}, follow_redirects=False)
    # should redirect back to form
    assert resp.status_code == 302
    assert "/tools/text-to-speech" in resp.headers.get("Location", "")


def test_video_downloader_direct_mp4_real_download(tmp_path):
    url = os.environ.get("SNPRO_TEST_VIDEO_URL") or "https://interactive-examples.mdn.mozilla.net/media/cc0-videos/flower.mp4"
    if not url.startswith("https://interactive-examples.mdn.mozilla.net/"):
        pytest.skip("Only the approved MDN CC0 sample URL is authorized for this test")
    app, db, uid = _make_app(tmp_path)
    from models import Job
    with app.app_context():
        job = Job(user_id=uid, tool="video_download", input_label=url[:120], status="pending", message="Queued")
        db.session.add(job)
        db.session.commit()
        job_id = job.id
        out_dir = os.path.join(app.config["STORAGE_ROOT"], str(uid), "outputs", "video_download", str(job_id))
        os.makedirs(out_dir, exist_ok=True)
        from app.tools.tasks import task_download_video
        task_download_video.run(job_id, url, "video", out_dir)
        db.session.expire_all()
        job = db.session.get(Job, job_id)
        assert job.status == "success"
        full = Path(app.config["STORAGE_ROOT"]) / job.result_path
        assert full.exists()
        assert full.stat().st_size > 100000
    probe = _ffprobe(full)
    fmt = probe["format"]
    assert float(fmt["duration"]) > 1.0
    streams = probe.get("streams", [])
    assert any(s.get("codec_type") == "video" for s in streams)
