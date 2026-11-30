"""Read camera audio and video frames with ffmpeg through go2rtc."""

import asyncio

RTSP_INPUT = ("-rtsp_transport", "tcp")  # Input options for RTSP streams


def pcm_chunk_size(ms: int = 80, rate: int = 16000) -> int:
    """Return the byte count for `ms` milliseconds of 16-bit mono PCM."""
    return rate * 2 * ms // 1000


def split_jpegs(buf: bytes) -> tuple[list[bytes], bytes]:
    """Split the buffer into complete JPEG frames and the incomplete remainder."""
    frames = []
    while (end := buf.find(b"\xff\xd9")) != -1:  # JPEG end marker
        start = buf.find(b"\xff\xd8")  # JPEG start marker
        if 0 <= start < end:
            frames.append(buf[start : end + 2])
        buf = buf[end + 2 :]
    return frames, buf


async def _stop(proc: asyncio.subprocess.Process) -> None:
    """Stop ffmpeg and wait for it to exit."""
    if proc.returncode is None:
        try:
            proc.kill()
        except ProcessLookupError:
            pass
    await proc.wait()


async def pcm_chunks(url: str, ms: int = 80, input_args=RTSP_INPUT, retry: bool = True):
    """Yield 16 kHz, 16-bit mono PCM in `ms`-millisecond chunks and retry by default."""
    size = pcm_chunk_size(ms)
    while True:
        proc = await asyncio.create_subprocess_exec(
            "ffmpeg", "-loglevel", "error", "-fflags", "nobuffer", "-flags", "low_delay",
            *input_args, "-i", url,
            "-vn", "-ac", "1", "-ar", "16000", "-f", "s16le", "-",
            stdout=asyncio.subprocess.PIPE,
        )  # fmt: skip
        try:
            while True:
                yield await proc.stdout.readexactly(size)
        except asyncio.IncompleteReadError:
            pass  # End of stream
        finally:
            await _stop(proc)
        if not retry:
            return
        await asyncio.sleep(2)


async def jpeg_frames(url: str, every_s: float = 2.0, input_args=RTSP_INPUT, retry: bool = True):
    """Yield JPEG frames at most 1024 pixels wide every `every_s` seconds."""
    while True:
        proc = await asyncio.create_subprocess_exec(
            "ffmpeg", "-loglevel", "error", *input_args, "-i", url, "-an",
            "-vf", f"fps={1 / every_s:.3f},scale='min(1024,iw)':-2",
            "-f", "image2pipe", "-c:v", "mjpeg", "-q:v", "5", "-",
            stdout=asyncio.subprocess.PIPE,
        )  # fmt: skip
        buf = b""
        try:
            while chunk := await proc.stdout.read(65536):
                frames, buf = split_jpegs(buf + chunk)
                for frame in frames:
                    yield frame
        finally:
            await _stop(proc)
        if not retry:
            return
        await asyncio.sleep(2)
