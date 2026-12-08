import io
import struct
import wave
from pathlib import Path

import pytest

from assistant.audio import RingBuffer, chunk_pcm, pcm_duration, read_wav, silence, tone, wav_header


def test_wav_header_round_trips_with_wave() -> None:
    pcm = bytes(range(16))
    with wave.open(io.BytesIO(wav_header(24000, channels=2, data_size=len(pcm)) + pcm)) as wav:
        assert wav.getframerate() == 24000
        assert wav.getnchannels() == 2
        assert wav.getsampwidth() == 2
        assert wav.getnframes() == 4
        assert wav.readframes(4) == pcm


def test_streaming_wav_header_uses_unknown_sizes() -> None:
    header = wav_header(24000)
    assert len(header) == 44
    assert struct.unpack_from("<I", header, 4) == (0xFFFFFFFF,)
    assert struct.unpack_from("<I", header, 40) == (0xFFFFFFFF,)


def test_wav_header_accounts_for_odd_payload_padding() -> None:
    header = wav_header(8000, bits=8, data_size=3)
    assert struct.unpack_from("<I", header, 4) == (40,)
    assert struct.unpack_from("<I", header, 40) == (3,)


def test_pcm_duration_accounts_for_channels_and_sample_width() -> None:
    assert pcm_duration(24000, 8000, channels=2, bits=24) == 0.5


def test_tone_has_expected_length_and_fades_to_zero() -> None:
    pcm = tone()
    assert len(pcm) == 7200
    samples = struct.unpack("<3600h", pcm)
    assert samples[0] == samples[-1] == 0
    assert max(map(abs, samples[:24])) < 300
    assert max(map(abs, samples[-24:])) < 300
    assert max(samples) > 9000


def test_silence_is_zero_filled() -> None:
    assert silence(0.125, 8000) == bytes(2000)


def test_read_wav_reads_pcm_written_by_wave(tmp_path: Path) -> None:
    path = tmp_path / "stereo.wav"
    pcm = struct.pack("<4h", 1, -2, 300, -400)
    with wave.open(str(path), "wb") as wav:
        wav.setparams((2, 2, 24000, 0, "NONE", "not compressed"))
        wav.writeframes(pcm)

    assert read_wav(path) == (pcm, 24000, 2)


@pytest.mark.parametrize("bits", [8, 12, 24])
def test_read_wav_rejects_other_bit_depths(tmp_path: Path, bits: int) -> None:
    path = tmp_path / "unsupported.wav"
    path.write_bytes(wav_header(8000, bits=bits, data_size=0))
    with pytest.raises(ValueError, match="16-bit PCM"):
        read_wav(path)


def test_read_wav_rejects_other_encodings(tmp_path: Path) -> None:
    path = tmp_path / "float.wav"
    header = bytearray(wav_header(8000, bits=32, data_size=0))
    struct.pack_into("<H", header, 20, 3)  # IEEE float
    path.write_bytes(header)
    with pytest.raises(ValueError, match="16-bit PCM"):
        read_wav(path)


def test_chunk_pcm_yields_short_final_chunk() -> None:
    assert list(chunk_pcm(b"abcdefg", 3)) == [b"abc", b"def", b"g"]
    assert list(chunk_pcm(b"", 3)) == []
    with pytest.raises(ValueError, match="positive"):
        list(chunk_pcm(b"abc", 0))


def test_ring_buffer_evicts_oldest_chunks_and_tracks_duration() -> None:
    buffer = RingBuffer(0.5, rate=8)
    buffer.append(b"aabb")
    buffer.append(b"ccdd")
    assert buffer.duration_s == 0.5
    buffer.append(b"ee")
    assert buffer.chunks() == (b"ccdd", b"ee")
    assert buffer.duration_s == 0.375
    buffer.clear()
    assert buffer.chunks() == ()
    assert buffer.duration_s == 0.0


def test_ring_buffer_evicts_an_oversized_chunk() -> None:
    buffer = RingBuffer(0.5, rate=8)
    buffer.append(b"aabb")
    buffer.append(b"ccddeeffgg")
    assert buffer.chunks() == ()
    assert buffer.duration_s == 0.0
