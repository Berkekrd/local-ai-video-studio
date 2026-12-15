# Verification Report

This document distinguishes verified automated and hardware-tested checks from paths that remain mocked or environment-dependent.

## 1. Automated Verification Summary

| Check | Scope | Result |
| :--- | :--- | :--- |
| **Unit & API Test Suite** | `tests/test_api.py`, `tests/test_assistant.py`, `tests/test_core.py`, `tests/test_comfy_tracking.py`, `tests/test_v2_features.py` | **39 tests passing** via `python -m unittest discover -s tests -v` |
| **Docker Compose Validation** | `compose.yaml`, `compose.cpu.yaml`, `compose.offline.yaml`, `compose.assistant.yaml`, `compose.cloud.yaml` | All 5 profile combinations pass `docker compose config --quiet` |
| **FFmpeg Multi-Format Pipeline** | `scripts/ffmpeg_smoke.py` + `tests/test_v2_features.py` (`9:16` / `16:9` / `1:1`, `xfade` transitions, ASS karaoke subtitles, `sidechaincompress` audio ducking, 6 camera motions, LTX PNG sequence assembly) | Verified H.264/AAC MP4 output with exact resolution checks and full-stream decode (`exit 0`) |
| **SQLite WAL & Real-Time SSE** | `app/store.py`, `GET /api/jobs/{id}/stream`, `POST /api/jobs/{id}/scenes/{index}/reroll` | Verified SQLite persistence, SSE `text/event-stream` delivery, and cached single-scene re-roll |
| **LTX-Video Workflow Integrity** | `workflows/ltxv-i2v-lowvram-api.json` | Verified 32px spatial grid & `8n+1` frame constraints using native ComfyUI `v0.3.76` core nodes |
| **CI Automation** | `.github/workflows/ci.yml` | Runs unit tests, Python bytecode compilation, Compose validation, and FFmpeg smoke test on every push and PR |

## 2. Reference Hardware End-to-End Verification

Full live container verification was conducted on a consumer laptop GPU to validate real low-VRAM production behavior:

- **Reference Environment**: Windows 11 (WSL 2 + Docker Linux engine), Intel Core i7-14700HX, 32 GB RAM, NVIDIA GeForce RTX 4050 Laptop GPU (`6,141 MiB` VRAM), PyTorch `2.5.1+cu124`.

| Subsystem | Verified Behavior |
| :--- | :--- |
| **Container GPU Passthrough & CUDA** | `nvidia-smi` inside container exited `0` (`RTX 4050 Laptop / 6141 MiB`); CUDA tensor sum (`64.0`) passed with ComfyUI `LOW_VRAM` active. Peak observed VRAM during rendering: `~3,057 MiB`. |
| **CPU LLM Script & Safety Pass** | `qwen3:4b` (Q4_K_M, `2.5 GB`) ran 100% on CPU (`num_gpu: 0`, thinking disabled, single worker). Risky drafts were blocked at API level (`HTTP 422`); human review gate enforced before rendering. |
| **Scene Image Generation** | DreamShaper 8 (`2,132,625,894` bytes, publisher SHA256 verified) rendered `432×768` (batch 1, 20 Euler steps) via ComfyUI with live WebSocket progress and resilient HTTP polling. |
| **Offline Piper TTS** | MIT-licensed Turkish `ilkiz` ONNX voice (`63,516,174` bytes, SHA256 verified) synthesized non-silent `22050 Hz` WAV audio inside the air-gapped Docker network. |
| **Full Vertical MP4 Episodes** | Multiple multi-scene episodes rendered end-to-end (`1080×1920`, H.264/AAC, `25 fps`, burned SRT subtitles using DejaVu Sans with Turkish glyph checks). Full FFmpeg re-decode returned `exit 0`. |
| **Browser Playback & Streaming** | Studio UI returned `HTTP 200`; MP4 `Range` requests returned `HTTP 206` (`video/mp4`) with stable `<video>` playback (`readyState: 4`) across live polling updates. |
| **Long-Running ComfyUI Tracking & Retry** | Verified `SaveImage` unique prefixing, cache re-save handling, downloadable `production.log`, and `/api/jobs/{id}/retry` resuming approved plans cleanly. |
| **Reference Import & Analysis** | Verified public Reel download via `yt-dlp` + FFmpeg merge, keyframe extraction, and local Ollama vision/summary pipeline. |

## 3. Known Limitations & Non-Hardware-Tested Paths

- **CUDA OOM Fallback Path**: The automatic `360×640` single-scene retry path after `CUDA out of memory` is covered by code/unit checks rather than artificially exhausting GPU memory during live runs.
- **LTX-Video Live GPU Render**: The `local_video` workflow (`workflows/ltxv-i2v-lowvram-api.json`), ComfyUI graph bindings, and FFmpeg PNG-sequence-to-MP4 assembly are validated by automated tests and local FFmpeg checks; full multi-GB LTX-Video GPU weight benchmarks depend on host VRAM and model download (`scripts/download_models.py --video`).
- **Cloud Provider Adapter (`huggingface`)**: Tested via unit mocks for explicit consent gating and token isolation; intentionally disabled by default (`ENABLE_CLOUD_ENGINE=0`) to guarantee zero-cost local operation.
- **Content Review**: Local LLM safety auditing and keyword guards are an assistive layer and do not replace human review prior to publishing.
