"""Test zamykający etap 1: zapisuje próbkę dźwięku i jedną klatkę z kamery.

Użycie: uv run python -m assistant.probe rtsp://127.0.0.1:8554/pokoj
"""

import argparse
import asyncio
import wave
from contextlib import aclosing

from assistant.camera_in import RTSP_INPUT, jpeg_frames, pcm_chunks


async def probe(url: str, seconds: float = 5.0, input_args=RTSP_INPUT) -> tuple[float, int]:
    """Zapisuje probe.wav i probe.jpg; zwraca (sekundy dźwięku, rozmiar klatki w bajtach)."""
    chunks = []
    async with aclosing(pcm_chunks(url, input_args=input_args, retry=False)) as audio:
        async for chunk in audio:
            chunks.append(chunk)
            if len(chunks) * 0.08 >= seconds:
                break
    with wave.open("probe.wav", "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(16000)
        wav.writeframes(b"".join(chunks))

    async with aclosing(jpeg_frames(url, 1.0, input_args=input_args, retry=False)) as video:
        jpeg = await anext(video, b"")
    with open("probe.jpg", "wb") as f:
        f.write(jpeg)
    return len(chunks) * 0.08, len(jpeg)


def main() -> None:
    parser = argparse.ArgumentParser(description="Próbka dźwięku i obrazu z kamery.")
    parser.add_argument("url", help="np. rtsp://127.0.0.1:8554/pokoj")
    parser.add_argument("--seconds", type=float, default=5.0)
    args = parser.parse_args()
    audio_s, jpeg_bytes = asyncio.run(probe(args.url, args.seconds))
    print(f"probe.wav: {audio_s:.1f} s, probe.jpg: {jpeg_bytes} B")
    if audio_s < args.seconds or jpeg_bytes == 0:
        raise SystemExit("Brak dźwięku albo obrazu - sprawdź kamerę i go2rtc.")


if __name__ == "__main__":
    main()
