# Architecture

```mermaid
flowchart LR
  cam[Reolink camera] -- RTSP --> g2r[go2rtc]
  g2r -- PCM + JPEG --> app[cam-voice-assistant]
  app <-- WebSocket --> ai[Gemini Live API]
  app -- WAV over HTTP --> g2r
  g2r -- ONVIF backchannel --> cam
```
