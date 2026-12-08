"""Helpers for PCM audio and RIFF/WAVE files."""

import math
import struct
import sys
import wave
from array import array
from collections import deque
from collections.abc import Iterator
from os import PathLike
from typing import BinaryIO

_S16_BYTES = 2
_UNKNOWN_SIZE = 0xFFFFFFFF


def wav_header(rate: int, channels: int = 1, bits: int = 16, data_size: int | None = None) -> bytes:
    """Build a PCM WAV header. Pad an odd-sized payload with one byte when writing it."""
    block_align = channels * ((bits + 7) // 8)
    if data_size is None:
        riff_size = data_size = _UNKNOWN_SIZE
    else:
        riff_size = 36 + data_size + data_size % 2
    return struct.pack(
        "<4sI4s4sIHHIIHH4sI",
        b"RIFF",
        riff_size,
        b"WAVE",
        b"fmt ",
        16,
        1,
        channels,
        rate,
        rate * block_align,
        block_align,
        bits,
        b"data",
        data_size,
    )


def pcm_duration(nbytes: int, rate: int, channels: int = 1, bits: int = 16) -> float:
    """Return the duration in seconds of a PCM byte count."""
    return nbytes / (rate * channels * ((bits + 7) // 8))


def tone(
    freq_hz: float = 880,
    seconds: float = 0.15,
    rate: int = 24000,
    volume: float = 0.3,
    fade_ms: float = 10,
) -> bytes:
    """Generate a sine tone in signed 16-bit little-endian mono PCM."""
    if not 0 <= volume <= 1:
        raise ValueError("volume must be between 0 and 1")
    sample_count = int(seconds * rate)
    fade_samples = min(int(fade_ms * rate / 1000), sample_count // 2)
    amplitude = 32767 * volume
    phase_step = math.tau * freq_hz / rate
    pcm = bytearray(sample_count * _S16_BYTES)
    for index in range(sample_count):
        distance = min(index, sample_count - 1 - index)
        gain = 1.0
        if distance < fade_samples:
            gain = (1 - math.cos(math.pi * distance / fade_samples)) / 2
        sample = round(amplitude * gain * math.sin(index * phase_step))
        struct.pack_into("<h", pcm, index * _S16_BYTES, sample)
    return bytes(pcm)


def silence(seconds: float, rate: int) -> bytes:
    """Generate silence in signed 16-bit little-endian mono PCM."""
    return bytes(int(seconds * rate) * _S16_BYTES)


def _is_16_bit_pcm(source: BinaryIO) -> bool:
    # wave rounds bit depths up to bytes. Read the fmt field to check for exactly 16 bits.
    source.seek(12)
    while header := source.read(8):
        chunk_id, size = struct.unpack("<4sI", header)
        if chunk_id == b"fmt ":
            fmt = source.read(min(size, 20))
            format_tag = struct.unpack_from("<H", fmt)[0]
            bits = struct.unpack_from("<H", fmt, 14)[0]
            if format_tag == 0xFFFE:  # WAVE_FORMAT_EXTENSIBLE
                valid_bits = struct.unpack_from("<H", fmt, 18)[0]
                return bits == valid_bits == 16
            return bits == 16
        source.seek(size + size % 2, 1)
    raise ValueError("WAV file is missing the format chunk")


def read_wav(path: str | PathLike[str]) -> tuple[bytes, int, int]:
    """Read 16-bit PCM WAV and return little-endian samples, sample rate, and channels."""
    try:
        with open(path, "rb") as source, wave.open(source, "rb") as wav:
            if wav.getsampwidth() != _S16_BYTES or not _is_16_bit_pcm(source):
                raise ValueError("WAV file must contain 16-bit PCM")
            # Restore the stream position before wave reads audio.
            wav.rewind()
            pcm = wav.readframes(wav.getnframes())
            if sys.byteorder == "big":
                samples = array("h", pcm)
                samples.byteswap()
                pcm = samples.tobytes()
            return pcm, wav.getframerate(), wav.getnchannels()
    except (wave.Error, EOFError, struct.error) as exc:
        raise ValueError("Expected a valid 16-bit PCM WAV file") from exc


def chunk_pcm(pcm: bytes, chunk_bytes: int) -> Iterator[bytes]:
    """Yield byte chunks, with a possibly shorter final chunk."""
    if chunk_bytes <= 0:
        raise ValueError("chunk_bytes must be positive")
    for offset in range(0, len(pcm), chunk_bytes):
        yield pcm[offset : offset + chunk_bytes]


class RingBuffer:
    """Keep recent 16-bit mono PCM, evicting whole chunks from oldest to newest."""

    def __init__(self, max_seconds: float, rate: int = 16000) -> None:
        """Set the capacity in seconds, rounded down to a whole sample."""
        if max_seconds < 0 or rate <= 0:
            raise ValueError("max_seconds must be non-negative and rate must be positive")
        self._rate = rate
        self._max_bytes = int(max_seconds * rate) * _S16_BYTES
        self._chunks: deque[bytes] = deque()
        self._nbytes = 0

    def append(self, chunk: bytes) -> None:
        """Append PCM, discarding oldest chunks until the capacity is met."""
        if chunk:
            self._chunks.append(chunk)
            self._nbytes += len(chunk)
            while self._nbytes > self._max_bytes:
                self._nbytes -= len(self._chunks.popleft())

    def chunks(self) -> tuple[bytes, ...]:
        """Return a snapshot of the chunks from oldest to newest."""
        return tuple(self._chunks)

    def clear(self) -> None:
        """Discard all buffered audio."""
        self._chunks.clear()
        self._nbytes = 0

    @property
    def duration_s(self) -> float:
        """Return the duration of the retained audio in seconds."""
        return pcm_duration(self._nbytes, self._rate)
