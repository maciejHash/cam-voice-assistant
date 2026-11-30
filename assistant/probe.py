"""Save an audio sample and one video frame from the camera.

Usage: uv run python -m assistant.probe rtsp://127.0.0.1:8554/pokoj
"""

import argparse
import asyncio
import wave
from contextlib import aclosing

from assistant.camera_in import RTSP_INPUT, jpeg_frames, pcm_chunks


async def probe(url: str, seconds: float = 5.0, input_args=RTSP_INPUT) -> tuple[float, int]:
    """Write probe.wav and probe.jpg and return the audio duration and JPEG byte count."""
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


def add_probe_arguments(parser: argparse.ArgumentParser) -> None:
    """Add the probe arguments shared by both CLI entry points."""
    parser.add_argument("url", help="e.g. rtsp://127.0.0.1:8554/pokoj")
    parser.add_argument("--seconds", type=float, default=5.0)


def run_probe(url: str, seconds: float) -> None:
    """Run the probe and report the result on the command line."""
    audio_s, jpeg_bytes = asyncio.run(probe(url, seconds))
    print(f"probe.wav: {audio_s:.1f} s, probe.jpg: {jpeg_bytes} B")
    if audio_s < seconds or jpeg_bytes == 0:
        raise SystemExit("Audio or video is missing. Check the camera and go2rtc.")


def main() -> None:
    """Run the standalone probe CLI."""
    parser = argparse.ArgumentParser(description="Capture a sample of camera audio and video.")
    add_probe_arguments(parser)
    args = parser.parse_args()
    run_probe(args.url, args.seconds)


if __name__ == "__main__":
    main()
