# Architecture

```mermaid
flowchart LR
  cam[Reolink camera] -- RTSP --> g2r[go2rtc]
  g2r -- PCM + JPEG --> app[cam-voice-assistant]
  app <-- WebSocket --> ai[Gemini Live API]
  app -- WAV over HTTP --> g2r
  g2r -- ONVIF backchannel --> cam
```

## Audio helpers

`assistant.audio` generates PCM WAV headers. Pass the PCM byte count as `data_size`
for a file, or omit it to write `0xFFFFFFFF` in both size fields for streaming.
`read_wav()` loads 16-bit PCM WAV files and returns little-endian samples, the sample
rate, and the channel count.

`tone()` generates a 150 ms, 880 Hz cue at 24 kHz with a fade at each end.
`silence()` generates zero samples. Both return 16-bit little-endian mono PCM.
`pcm_duration()` calculates the audio duration, and `chunk_pcm()` splits PCM by
byte count.

`RingBuffer` keeps recent 16-bit mono audio within the configured duration, at
16 kHz by default. It evicts whole chunks from the oldest forward. A chunk
larger than the capacity leaves the buffer empty.
