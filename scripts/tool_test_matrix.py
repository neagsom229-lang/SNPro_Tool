import os
import ast

def generate_matrix():
    tools = {
        "video_downloader": ["video_downloader", "video-downloader"],
        "speech_to_text": ["speech_to_text", "speech-to-text"],
        "video_to_frames": ["video_to_frames", "video-to-frames"],
        "pdf_to_word": ["pdf_to_word", "pdf-to-word"],
        "images_to_video": ["images_to_video", "images-to-video"],
        "qr_code": ["qr_code", "qr-code"],
        "text_to_speech": ["text_to_speech", "text-to-speech"],
        "background_remover": ["background_remover", "background-remover"],
        "background_replacer": ["background_replacer", "background-replacer"],
        "photo_repair": ["photo_repair", "photo-repair"],
        "audio_remover": ["audio_remover", "audio-remover"],
        "video_enhancer": ["video_enhancer", "video-enhancer"],
        "speech_translator": ["speech_translator", "speech-translator"],
        "combine_pdf": ["combine_pdf", "combine-pdf"],
        "video_speech_translator": ["video_speech_translator", "video-speech-translator"],
        "auto_edit_video": ["auto_edit_video", "auto-edit-video"]
    }

    tool_status = {t: "real" for t in tools}
    tool_notes = {t: "No patches / local execution" for t in tools}

    test_dir = "tests"
    for filename in os.listdir(test_dir):
        if not filename.endswith(".py"):
            continue
        path = os.path.join(test_dir, filename)
        with open(path, "r", encoding="utf-8") as f:
            code = f.read()
            try:
                tree = ast.parse(code, filename=filename)
            except Exception:
                continue

        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef) and node.name.startswith("test_"):
                # Extract code string of this test function
                func_code = ast.get_source_segment(code, node) or ""
                for t, keys in tools.items():
                    if any(k in node.name or k in func_code for k in keys):
                        if "apply_async" in func_code:
                            tool_status[t] = "mocked"
                            tool_notes[t] = "Patched apply_async"
                        elif "patch" in func_code or "mock" in func_code:
                            if tool_status[t] != "mocked":
                                tool_status[t] = "partial"
                                tool_notes[t] = "Patched helpers/API"

    print("\n| Tool Name | Engine Test Status | Notes |")
    print("|---|---|---|")
    for t in tools:
        print(f"| {t} | {tool_status[t]} | {tool_notes[t]} |")

if __name__ == "__main__":
    generate_matrix()
