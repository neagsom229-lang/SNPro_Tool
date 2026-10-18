import os
import ast

def generate_matrix():
    tools = [
        "video_downloader", "speech_to_text", "video_to_frames", "pdf_to_word",
        "images_to_video", "qr_code", "text_to_speech", "background_remover",
        "background_replacer", "photo_repair", "audio_remover", "video_enhancer",
        "speech_translator", "combine_pdf", "video_speech_translator", "auto_edit_video"
    ]

    # Parse tests/ with AST to resolve test functions and patches
    tool_patches = {t: [] for t in tools}
    test_dir = "tests"
    for filename in os.listdir(test_dir):
        if not filename.endswith(".py"):
            continue
        path = os.path.join(test_dir, filename)
        with open(path, "r", encoding="utf-8") as f:
            try:
                tree = ast.parse(f.read(), filename=filename)
            except Exception:
                continue

        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef) and node.name.startswith("test_"):
                # Find which tool this test exercises
                matched_tool = None
                for t in tools:
                    if t in node.name or t.replace("_", "") in node.name.replace("_", ""):
                        matched_tool = t
                        break
                
                # Find patches in decorators or body
                patches = []
                for deco in node.decorator_list:
                    if isinstance(deco, ast.Call) and isinstance(deco.func, ast.Name) and "patch" in deco.func.id:
                        for arg in deco.args:
                            if isinstance(arg, ast.Constant):
                                patches.append(str(arg.value))
                            elif isinstance(arg, ast.Str): # Python <3.8 fallback
                                patches.append(arg.s)
                
                for subnode in ast.walk(node):
                    if isinstance(subnode, ast.Call) and isinstance(subnode.func, ast.Name) and "patch" in subnode.func.id:
                        for arg in subnode.args:
                            if isinstance(arg, ast.Constant):
                                patches.append(str(arg.value))
                            elif isinstance(arg, ast.Str):
                                patches.append(arg.s)

                if matched_tool and patches:
                    tool_patches[matched_tool].extend(patches)

    print("\n| Tool Name | Engine Test Status | Patches / Mocks Reported |")
    print("|---|---|---|")
    for t in tools:
        patches = list(set(tool_patches[t]))
        if not patches:
            status = "real"
            notes = "No patches / local execution"
        elif any("apply_async" in p or "gtts" in p or "transcribe" in p or "replicate" in p or "openai" in p for p in patches):
            status = "mocked"
            notes = f"Patched: {', '.join(patches[:2])}"
        else:
            status = "partial"
            notes = f"Patched helpers: {', '.join(patches[:2])}"
        print(f"| {t} | {status} | {notes} |")

if __name__ == "__main__":
    generate_matrix()
