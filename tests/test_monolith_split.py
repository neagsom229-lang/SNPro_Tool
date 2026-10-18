import pytest
from app import create_app
import extensions

@pytest.fixture
def app():
    app = create_app()
    app.config["TESTING"] = True
    return app

def test_monolith_split_parity(app):
    with app.app_context():
        endpoints = [rule.endpoint for rule in app.url_map.iter_rules()]
        assert "tools.video_downloader" in endpoints
        assert "tools.speech_to_text" in endpoints
        assert "tools.pdf_to_word" in endpoints
        assert "tools.qr_code" in endpoints
        assert "tools.images_to_video" in endpoints
        assert "tools.text_to_speech" in endpoints
        assert "tools.background_remover" in endpoints
        assert "tools.background_replacer" in endpoints
        assert "tools.photo_repair" in endpoints
        assert "tools.audio_remover" in endpoints
        assert "tools.video_enhancer" in endpoints
        assert "tools.speech_translator" in endpoints
        assert "tools.combine_pdf" in endpoints
        assert "tools.video_speech_translator" in endpoints
        assert "tools.auto_edit_video" in endpoints

        assert extensions.celery is not None
        task_names = list(extensions.celery.tasks.keys())
        expected_tasks = [
            "app.tools.tasks.task_download_video",
            "app.tools.tasks.task_speech_to_text",
            "app.tools.tasks.task_video_to_frames",
            "app.tools.tasks.task_pdf_to_word",
            "app.tools.tasks.task_images_to_video",
            "app.tools.tasks.task_remove_background",
            "app.tools.tasks.task_replace_background",
            "app.tools.tasks.task_repair_photo",
            "app.tools.tasks.task_remove_audio",
            "app.tools.tasks.task_enhance_video",
            "tools.translate_speech_task",
            "app.tools.tasks.task_combine_to_pdf",
            "app.tools.tasks.task_translate_video_speech",
            "app.tools.tasks.task_auto_edit_video",
            "tools.cleanup_old_jobs",
            "tools.watchdog_stuck_jobs",
        ]
        for t in expected_tasks:
            assert t in task_names, f"Missing task {t} in celery tasks"
