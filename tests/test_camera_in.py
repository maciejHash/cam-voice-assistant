import asyncio
import shutil
import subprocess

import pytest

from assistant.camera_in import jpeg_frames, pcm_chunk_size, pcm_chunks, split_jpegs

SOI, EOI = b"\xff\xd8", b"\xff\xd9"
needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg is unavailable")


def test_pcm_chunk_size_80ms():
    assert pcm_chunk_size(80) == 2560  # 1280 samples of 2 bytes each


def test_split_jpegs_returns_frames_and_rest():
    data = SOI + b"AAA" + EOI + SOI + b"BBB" + EOI + SOI + b"CC"
    frames, rest = split_jpegs(data)
    assert frames == [SOI + b"AAA" + EOI, SOI + b"BBB" + EOI]
    assert rest == SOI + b"CC"


def test_split_jpegs_skips_garbage():
    frames, rest = split_jpegs(b"xx" + EOI + SOI + b"A" + EOI)
    assert frames == [SOI + b"A" + EOI]
    assert rest == b""


@pytest.fixture(scope="module")
def sample_video(tmp_path_factory):
    path = tmp_path_factory.mktemp("media") / "sample.mp4"
    cmd = [
        "ffmpeg", "-loglevel", "error",
        "-f", "lavfi", "-i", "testsrc=size=1280x720:rate=10",
        "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=16000",
        "-t", "3", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(path),
    ]  # fmt: skip
    subprocess.run(cmd, check=True)
    return str(path)


async def _collect(gen):
    return [item async for item in gen]


@needs_ffmpeg
def test_pcm_chunks_from_file(sample_video):
    chunks = asyncio.run(_collect(pcm_chunks(sample_video, input_args=(), retry=False)))
    assert len(chunks) >= 30  # About 3 seconds in 80 ms chunks
    assert all(len(c) == 2560 for c in chunks)


@needs_ffmpeg
def test_jpeg_frames_from_file(sample_video):
    frames = asyncio.run(_collect(jpeg_frames(sample_video, 1.0, input_args=(), retry=False)))
    assert len(frames) >= 2
    assert all(f.startswith(SOI) and f.endswith(EOI) for f in frames)
