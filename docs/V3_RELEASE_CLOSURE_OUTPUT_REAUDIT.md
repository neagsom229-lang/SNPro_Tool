# V3 Release Closure — Output Re-audit

Date: 2027-01-01. Independent inspection of actual output artifacts (not filenames/claims).

| Tool | Artifact | Validation | Result |
|---|---|---|---|
| QR Code | `tool-outputs/qr.png` | PNG 492x492; OpenCV QR decode payload = `https://example.com` (exact match) | PASS |
| Combine to PDF | `tool-outputs/combined.pdf` | PyMuPDF parsed; 3 pages; texts contain page1/page2/Second PDF + page markers | PASS |
| PDF to Word | `tool-outputs/sample.docx` | DOCX zip contains `word/document.xml`; python-docx paragraphs extracted: "SNPro test PDF page 1", "SNPro test PDF page 2" | PASS |
| Video to Frames | `tool-outputs/frames.zip` | 1 frame (`frame_00001.jpg`), PIL decode+verify OK, size 320x240 | PASS |
| Images to Video | `tool-outputs/images_to_video.mp4` | ffprobe: h264 320x240, duration 10.000000s, 20 frames; ffmpeg full decode OK (no stderr) | PASS |
| Audio Remover | `tool-outputs/muted.mp4` | ffprobe: video-only (h264 320x240), no audio stream; ffmpeg full decode OK | PASS |
| Speech to Text | `tool-outputs/speech_to_text.txt` | Text: "Hello this is a test for speech to text." (matches expected) | PASS |
| Auto-Edit Video | `tool-outputs/auto_edit.mp4` | ffprobe: h264 1920x1080, duration 5.000000s; ffmpeg full decode OK | PASS |
| Photo Repair (added) | `tool-outputs/photo_repair.png` | PNG 320x240 verified | PASS_LOCAL |
| Video Enhancer (added) | `tool-outputs/video_enhancer.mp4` | h264 320x240 + aac, full decode OK | PASS_LOCAL |

Notes:
- Images-to-video 10s duration confirmed by ffprobe (3 images at configured fps/slide behavior).
- Auto-edit byte size is not used as proof; stream/decode/duration validated.
- No secrets in logs. Cross-user download denial confirmed separately (403).