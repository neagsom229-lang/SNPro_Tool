import os
import subprocess
import pytest
from app import create_app
from app.tools.video_helpers import _moviepy_replace_audio

def test_moov_atom_before_mdat(tmp_path):
    out_dir = str(tmp_path)
    vid_path = os.path.join(out_dir, "test_input.mp4")
    wav_path = os.path.join(out_dir, "test_input.wav")
    out_video = os.path.join(out_dir, "test_output.mp4")

    # Generate small 2s test video and wav with ffmpeg
    subprocess.run([
        "ffmpeg", "-y", "-f", "lavfi", "-i", "testsrc=size=320x240:rate=30:duration=2",
        "-c:v", "libx264", "-preset", "ultrafast", vid_path
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

    subprocess.run([
        "ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=16000:cl=mono", "-t", "2",
        wav_path
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

    # Run video helper that outputs mp4 with faststart
    _moviepy_replace_audio(vid_path, wav_path, out_video)

    assert os.path.exists(out_video), "Output video should exist"

    with open(out_video, "rb") as f:
        data = f.read(500000) # read first 500KB

    moov_pos = data.find(b'moov')
    mdat_pos = data.find(b'mdat')

    assert moov_pos != -1, "MP4 should contain moov atom"
    assert mdat_pos != -1, "MP4 should contain mdat atom"
    assert moov_pos < mdat_pos, f"moov atom (pos {moov_pos}) must appear before mdat atom (pos {mdat_pos}) for faststart"
