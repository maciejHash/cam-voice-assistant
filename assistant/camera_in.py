"""Odbiór dźwięku i klatek z kamery (przez go2rtc) za pomocą ffmpeg."""

import asyncio

RTSP_INPUT = ("-rtsp_transport", "tcp")  # opcje wejścia dla strumienia RTSP


def pcm_chunk_size(ms: int = 80, rate: int = 16000) -> int:
    """Liczba bajtów PCM 16-bit mono w kawałku o długości `ms`."""
    return rate * 2 * ms // 1000


def split_jpegs(buf: bytes) -> tuple[list[bytes], bytes]:
    """Dzieli bufor na kompletne pliki JPEG; zwraca (klatki, niedokończona reszta)."""
    frames = []
    while (end := buf.find(b"\xff\xd9")) != -1:  # znacznik końca JPEG
        start = buf.find(b"\xff\xd8")  # znacznik początku JPEG
        if 0 <= start < end:
            frames.append(buf[start : end + 2])
        buf = buf[end + 2 :]
    return frames, buf


async def _stop(proc: asyncio.subprocess.Process) -> None:
    """Zatrzymuje ffmpeg i czeka na jego zakończenie."""
    if proc.returncode is None:
        try:
            proc.kill()
        except ProcessLookupError:
            pass
    await proc.wait()


async def pcm_chunks(url: str, ms: int = 80, input_args=RTSP_INPUT, retry: bool = True):
    """PCM 16 kHz / 16 bit / mono w kawałkach po `ms` ms; po zerwaniu łączy ponownie."""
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
            pass  # koniec strumienia
        finally:
            await _stop(proc)
        if not retry:
            return
        await asyncio.sleep(2)


async def jpeg_frames(url: str, every_s: float = 2.0, input_args=RTSP_INPUT, retry: bool = True):
    """Klatki JPEG (najwyżej 1024 px szerokości) co `every_s` sekund."""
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
