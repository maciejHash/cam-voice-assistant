import asyncio
import shutil
import subprocess
import wave

import pytest

from assistant.probe import probe


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="brak ffmpeg")
def test_probe_writes_wav_and_jpg(tmp_path, monkeypatch):
    video = tmp_path / "sample.mp4"
    cmd = [
        "ffmpeg", "-loglevel", "error",
        "-f", "lavfi", "-i", "testsrc=size=640x360:rate=10",
        "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=16000",
        "-t", "3", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(video),
    ]  # fmt: skip
    subprocess.run(cmd, check=True)
    monkeypatch.chdir(tmp_path)  # probe zapisuje pliki w bieżącym katalogu

    seconds, jpeg_bytes = asyncio.run(probe(str(video), 2.0, input_args=()))

    assert seconds >= 2.0 and jpeg_bytes > 0
    with wave.open("probe.wav", "rb") as wav:
        assert (wav.getnchannels(), wav.getframerate()) == (1, 16000)
    assert (tmp_path / "probe.jpg").read_bytes().startswith(b"\xff\xd8")
