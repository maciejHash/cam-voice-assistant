import asyncio
import shutil
import subprocess
import sys
import wave

import pytest

from assistant import probe


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg is unavailable")
def test_probe_writes_wav_and_jpg(tmp_path, monkeypatch):
    video = tmp_path / "sample.mp4"
    cmd = [
        "ffmpeg", "-loglevel", "error",
        "-f", "lavfi", "-i", "testsrc=size=640x360:rate=10",
        "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=16000",
        "-t", "3", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(video),
    ]  # fmt: skip
    subprocess.run(cmd, check=True)
    monkeypatch.chdir(tmp_path)  # The probe writes files in the working directory

    seconds, jpeg_bytes = asyncio.run(probe.probe(str(video), 2.0, input_args=()))

    assert seconds >= 2.0 and jpeg_bytes > 0
    with wave.open("probe.wav", "rb") as wav:
        assert (wav.getnchannels(), wav.getframerate()) == (1, 16000)
    assert (tmp_path / "probe.jpg").read_bytes().startswith(b"\xff\xd8")


def test_standalone_probe_reports_missing_media(monkeypatch, capsys):
    expected_url = "rtsp://127.0.0.1:8554/pokoj"

    async def capture(url: str, seconds: float) -> tuple[float, int]:
        assert url == expected_url
        assert seconds == 2.0
        return seconds, 0

    monkeypatch.setattr(sys, "argv", ["probe.py", expected_url, "--seconds", "2"])
    monkeypatch.setattr(probe, "probe", capture)

    with pytest.raises(SystemExit, match="Audio or video is missing"):
        probe.main()

    assert capsys.readouterr().out == "probe.wav: 2.0 s, probe.jpg: 0 B\n"
