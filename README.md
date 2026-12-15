# Local AI Video Studio

[![CI](https://github.com/Berkekrd/local-ai-video-studio/actions/workflows/ci.yml/badge.svg)](https://github.com/Berkekrd/local-ai-video-studio/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](Dockerfile)
[![Docker Compose](https://img.shields.io/badge/Docker%20Compose-v2.24%2B-2496ED?logo=docker&logoColor=white)](compose.yaml)
[![100% Local & Open Source](https://img.shields.io/badge/Cost-100%25%20Free%20%26%20Local-10B981)](#open-source-stack--models)

**A self-hosted, 100% free, open-source vertical (9:16) short-form AI video studio.**  
Generate scripts, review scenes, synthesize voiceovers, render AI visuals or AI motion clips, burn subtitles, and export `1080×1920` H.264/AAC MP4 videos completely offline—with zero mandatory API keys, zero cloud credits, and full cross-platform support (NVIDIA GPU or CPU).

---

## Interface Preview

![Local AI Video Studio — Dark Mode](docs/assets/studio-ui-dark.png)

<details>
<summary>View Light Mode screenshot</summary>

![Local AI Video Studio — Light Mode](docs/assets/studio-ui-light.png)

</details>

---

## Key Features

- **Two 100% Free Local Generation Engines**
  - **Fast Image + Cinematic Camera (`local`)**: Generates scene artwork via **DreamShaper 8 (SD 1.5)** in ComfyUI and applies dynamic FFmpeg Ken Burns camera motion (zoom-in, pan-left, pan-right, zoom-out) upscaled to `1080×1920` H.264/AAC.
  - **Local AI Motion Video (`local_video`)**: Runs open-weights **LTX-Video 2B Distilled FP8 + T5-XXL FP8** Image-to-Video using native ComfyUI `v0.3.76` core nodes (no custom nodes required), complete with automatic OOM fallback and smooth audio-matched assembly.
- **Local Scriptwriting & Dual-Pass Safety Review**: CPU-bound **Ollama (`qwen3:4b`)** drafts structured multi-scene narration, English visual prompts, and motion prompts. A second local pass audits safety and audience fit, and media rendering stays locked until explicit human approval.
- **Offline Reference Video Analysis**: Upload local MP4 files (up to 60 MB) or import reference Reels. Extract keyframes with **Qwen2.5-VL 3B** and transcribe speech offline with **Faster-Whisper Small** to carry character, style, and negative prompts straight into new productions.
- **Commercial-Ready Local TTS & Subtitles**: Offline **Piper TTS** ships with an MIT-licensed Turkish voice (`ilkiz`) and automatically discovers any additional `.onnx` voice models placed in `models/voices/`. Generates word-timed `.srt` subtitles automatically.
- **Series & Production Workspace**: Create reusable video series (`outputs/series.json`), edit per-scene narration/visual prompts/motion prompts/seeds, inspect live ComfyUI WebSocket/HTTP progress and downloadable `production.log` streams, retry failed jobs, and switch between **EN / TR** languages and dark/light themes in a clean zero-build modular frontend (`app/static/`).
- **Air-Gapped Production Network**: By default, `studio`, `ollama`, and `comfyui` run inside an internal Docker network (`local`) with no outbound internet access, exposed only through a localhost-bound Nginx gateway (`127.0.0.1:7860`). Optional cloud video rendering (`compose.cloud.yaml`) is disabled by default (`ENABLE_CLOUD_ENGINE=0`).

---

## Architecture

```mermaid
flowchart LR
    User["Web UI (127.0.0.1:7860)"] --> Nginx["Nginx Gateway<br/>(nginx:1.28-alpine)"]
    Nginx --> Studio["Studio Service<br/>FastAPI · Piper TTS · FFmpeg · Whisper"]

    subgraph Internal ["Docker Internal Network (local — no outbound internet)"]
        Studio --> Ollama["Ollama (CPU)<br/>qwen3:4b · qwen2.5vl:3b"]
        Studio --> ComfyUI["ComfyUI v0.3.76 (GPU / CPU)<br/>DreamShaper 8 · LTX-Video 2B FP8"]
    end

    Studio --> Outputs["./outputs/<job-id>/<br/>final.mp4 · captions.srt · voice.wav · logs"]
```

---

## Open-Source Stack & Models

All default models are downloaded once via `scripts/download_models.py` with SHA256 verification and never fetched automatically during generation.

| Role | Default Engine / Model | Compute | Approx. Size | License |
| :--- | :--- | :--- | :--- | :--- |
| **Script & Safety Review** | Ollama · `qwen3:4b` (Q4_K_M) | CPU (`num_gpu: 0`) | ~2.5 GB | Apache-2.0 |
| **Scene Artwork (`local`)** | ComfyUI `v0.3.76` · DreamShaper 8 (SD 1.5) | NVIDIA GPU (`--lowvram`) or CPU | ~2.13 GB | OpenRAIL-M / Commercial Image |
| **AI Motion Video (`local_video`)** | ComfyUI · LTX-Video 2B Distilled FP8 + T5-XXL FP8 | NVIDIA GPU or CPU (optional) | ~7.5 GB | LTX-Video Open / Apache-2.0 |
| **Reference Vision Analysis** | Ollama · `qwen2.5vl:3b` (optional) | CPU | ~2.2 GB | Apache-2.0 |
| **Offline Speech-to-Text** | `Systran/faster-whisper-small` (optional) | CPU | ~0.5 GB | MIT |
| **Offline Voice Synthesis** | Piper TTS (`piper-tts`) · Turkish `ilkiz` | CPU | ~63.5 MB | MIT (voice) / GPL-3.0 (engine) |
| **Video Assembly & Subtitles** | FFmpeg (`libx264`, AAC, SRT) | CPU | System pkg | LGPL / GPL |

> See [SOURCES_AND_LICENSES.md](SOURCES_AND_LICENSES.md) for exact model revisions, SHA256 checksums, and third-party license details.

---

## Requirements

- **Operating System**: macOS, Linux, or Windows 10/11 (WSL 2 + Linux containers).
- **Docker**: Docker Engine or Docker Desktop with **Docker Compose v2.24.4+** (required for `!override` / `!reset` profiles).
- **Python**: Python 3.10+ on the host (for running `scripts/download_models.py` and local unit tests).
- **Hardware**:
  - **Recommended**: 16+ GB RAM and an NVIDIA GPU with 6+ GB VRAM (CUDA 12.4 runtime included in container; do not install Linux NVIDIA drivers inside WSL 2—use the Windows host driver).
  - **CPU-Only Fallback**: Supported automatically on macOS, Linux, and non-NVIDIA systems via `compose.cpu.yaml` (slower rendering, full functionality).
- **Disk Space**:
  - **Core Setup** (LLM + DreamShaper 8 + Piper): ~5 GB models; **20+ GiB** free recommended (including Docker layers and renders).
  - **Full Setup (`--all`)** (adds LTX-Video + Vision + Whisper): ~15 GB models; **35–50+ GiB** free recommended.

---

## Quick Start

### macOS & Linux

```bash
git clone https://github.com/Berkekrd/local-ai-video-studio.git
cd local-ai-video-studio

# Option A: Core setup (LLM + DreamShaper 8 + Piper TTS)
./scripts/start.sh --download-models

# Option B: Full open-source setup (adds LTX-Video 2B + Qwen2.5-VL + Faster-Whisper)
./scripts/start.sh --download-all
```

> `scripts/start.sh` automatically detects whether an NVIDIA GPU is present and applies `compose.cpu.yaml` when running on Apple Silicon, Linux CPU, or machines without `nvidia-smi`. Add `--offline` to run in strict air-gapped mode (disabling the assistant network).

### Windows (PowerShell)

```powershell
git clone https://github.com/Berkekrd/local-ai-video-studio.git
cd local-ai-video-studio

# Option A: Core setup (NVIDIA GPU)
powershell -File scripts/start.ps1 -DownloadModels

# Option B: Full open-source setup (adds LTX-Video 2B + Vision + Whisper)
powershell -File scripts/start.ps1 -DownloadAll

# Add -Cpu if you do not have an NVIDIA GPU, or -Offline for strict offline isolation
powershell -File scripts/start.ps1 -DownloadAll -Cpu -Offline
```

### Manual Docker Compose Setup

```bash
cp .env.example .env
docker compose up -d --no-deps ollama
python3 scripts/download_models.py --all
docker compose build
docker compose -f compose.yaml -f compose.offline.yaml up -d --no-build --pull never
```

Open **[http://127.0.0.1:7860](http://127.0.0.1:7860)** in your browser once the containers are up.

---

## Model Management

`scripts/download_models.py` reads your `.env` file so downloaded weights always match runtime configuration, checks available disk space before starting, supports resumable transfers, and verifies publisher SHA256 hashes.

> **Why are weights mounted via `./models/` volumes instead of baked into Docker images?** Keeping multi-gigabyte open-weights files in bind-mounted volumes keeps Docker images small and fast to rebuild, preserves downloaded models across `docker compose down` and code updates, respects upstream model licenses, and lets production containers stay strictly offline.

| Flag | What It Downloads |
| :--- | :--- |
| *(no flags)* | DreamShaper 8 checkpoint, MIT-licensed Turkish Piper voice, and configured `OLLAMA_MODEL` |
| `--all` | All open-source local models: LLM + DreamShaper 8 + Piper + Qwen2.5-VL + Faster-Whisper + LTX-Video 2B & T5-XXL |
| `--video` | Adds LTX-Video 2B Distilled FP8 + T5-XXL FP8 (`scripts/install_video_models.py`) |
| `--vision` | Adds `VISION_MODEL` (`qwen2.5vl:3b`) via Ollama for reference frame analysis |
| `--whisper` | Adds offline `Systran/faster-whisper-small` into `outputs/assistant-models/` |
| `--images-only` | Downloads only the DreamShaper 8 checkpoint and Piper voice |
| `--min-free-gb N` | Overrides the minimum free disk space guard (default: `20` GiB, or `35` GiB with `--video`/`--all`) |

### Adding Custom Local Piper Voices

Place any commercially licensed Piper `.onnx` model and matching `.onnx.json` config inside `models/voices/`:

```text
models/voices/
├── tr_TR-commercial.onnx
├── tr_TR-commercial.onnx.json
├── MODEL_CARD.md
└── LICENSE_APPROVED.txt
```

The Studio UI automatically scans `models/voices/` for additional `.onnx` voices and lets you select or preview them directly. Set `VOICE=<filename.onnx>` in `.env` to change the default narrator.

---

## Docker Compose Profiles

Combine modular Compose overrides depending on your hardware and network policy:

| File | Purpose |
| :--- | :--- |
| `compose.yaml` | Base stack (`studio`, `web`, `ollama`, `comfyui` with NVIDIA GPU) |
| `compose.cpu.yaml` | Removes GPU reservation and runs ComfyUI with `--cpu` (macOS / Linux / CPU-only Windows) |
| `compose.offline.yaml` | Detaches `ollama` from the `download` network so all AI services run strictly offline |
| `compose.assistant.yaml` | Grants `studio` outbound access for optional Reel URL imports and Edge TTS previews |
| `compose.cloud.yaml` | Opt-in Hugging Face Inference Providers (`ENABLE_CLOUD_ENGINE=1`, requires `HF_TOKEN`) |

**Common combinations:**

```bash
# Strict air-gapped production (NVIDIA GPU)
docker compose -f compose.yaml -f compose.offline.yaml up -d --no-build --pull never

# Strict air-gapped production (CPU / Apple Silicon)
docker compose -f compose.yaml -f compose.cpu.yaml -f compose.offline.yaml up -d --no-build --pull never

# Opt-in cloud video engine (requires HF_TOKEN in .env and explicit UI consent)
docker compose -f compose.yaml -f compose.offline.yaml -f compose.cloud.yaml up -d --build studio

# Inspect logs or stop services (outputs and models in bind mounts are preserved)
docker compose logs --tail 100 studio comfyui ollama
docker compose down
```

---

## Configuration (`.env`)

Copy `.env.example` to `.env` to customize ports, models, and optional extensions:

| Variable | Default | Description |
| :--- | :--- | :--- |
| `STUDIO_PORT` | `7860` | Localhost port exposed by the Nginx gateway (`127.0.0.1:<port>`) |
| `OLLAMA_MODEL` | `qwen3:4b` | Local Ollama model used for script generation and safety review |
| `VISION_MODEL` | `qwen2.5vl:3b` | Local Ollama multimodal model for reference video keyframe analysis |
| `SUMMARY_MODEL` | `qwen3:4b` | Local Ollama model for reference transcript summarization |
| `CHECKPOINT` | `DreamShaper_8_pruned.safetensors` | SD 1.5 checkpoint in `models/comfyui/checkpoints/` |
| `LTX_CHECKPOINT` | `ltxv-2b-0.9.8-distilled-fp8.safetensors` | Local LTX-Video checkpoint for `local_video` motion generation |
| `LTX_TEXT_ENCODER` | `t5xxl_fp8_e4m3fn_scaled.safetensors` | T5-XXL FP8 text encoder in `models/comfyui/text_encoders/` |
| `VOICE` | `tr_TR-commercial.onnx` | Default local Piper voice filename inside `models/voices/` |
| `ENABLE_CLOUD_ENGINE` | `0` | Keeps cloud video providers hidden (`1` only via `compose.cloud.yaml`) |
| `HF_TOKEN` | *(empty)* | Optional Hugging Face token when `compose.cloud.yaml` is explicitly enabled |
| `HF_VIDEO_MODEL` | `Wan-AI/Wan2.2-TI2V-5B` | Optional cloud video model ID when cloud mode is enabled |

---

## Production Output & API

Each completed job writes a self-contained bundle under `outputs/<job-id>/`:

```text
outputs/<job-id>/
├── final.mp4            # 1080×1920 H.264/AAC vertical video with subtitles
├── voice.wav            # Concatenated narration audio
├── captions.srt         # Generated SRT subtitles
├── script.md            # Human-readable narration script
├── prompts.md           # English visual & motion prompts per scene
├── scenes.json          # Structured scene metadata
├── settings.json        # Snapshot of job parameters, runtime stats, & seed
├── verification.json    # Safety review & output validation record
├── production.log       # Full per-job execution log
└── scene-XX.*           # Individual scene PNGs, WAVs, clips, & ComfyUI graphs
```

### Core REST Endpoints

| Method | Endpoint | Purpose |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Runtime health, model availability, voice status, and engine readiness |
| `GET` / `POST` / `PUT` / `DELETE` | `/api/series`, `/api/series/{id}` | Manage reusable video series definitions |
| `GET` / `POST` / `DELETE` | `/api/jobs`, `/api/jobs/{id}` | List, create, inspect, or delete video jobs |
| `POST` | `/api/jobs/{id}/approve` | Approve reviewed scenes and start media rendering |
| `POST` | `/api/jobs/{id}/retry` | Retry a failed local job with saved settings |
| `GET` | `/api/jobs/{id}/files/{name}` | Stream or download job artifacts (`final.mp4`, `production.log`, etc.) |
| `POST` | `/api/references`, `/api/references/upload` | Analyze a reference URL or uploaded local MP4 (up to 60 MB) |
| `GET` / `POST` | `/api/voices`, `/api/voice-preview` | Discover local `.onnx` voices and synthesize short audio previews |

---

## Verification & Testing

### 1. Run Unit Tests

```bash
python3 -m unittest discover -s tests -v
```

### 2. End-to-End Smoke Verification

Verifies Docker Compose config, CUDA availability (when an NVIDIA GPU is present), ComfyUI image rendering, local Piper TTS synthesis, and `1080×1920` FFmpeg MP4 assembly:

```bash
# macOS / Linux
./scripts/verify.sh

# Windows PowerShell
powershell -File scripts/verify.ps1
```

### 3. Synthetic FFmpeg Pipeline Check (No AI Models Required)

```bash
python3 scripts/ffmpeg_smoke.py
```

> See [VERIFICATION.md](VERIFICATION.md) for the full automated test matrix and reference low-VRAM GPU hardware verification results.

---

## Troubleshooting

- **CUDA Out of Memory (`CUDA out of memory`)**: The pipeline automatically clears ComfyUI VRAM and retries the failed scene once at a reduced resolution (`360×640`), logging the fallback in `settings.json` and the UI. Close other GPU-heavy apps if OOM persists; the studio never silently falls back to paid cloud APIs.
- **Missing Checkpoint or Ollama Model**: Run `python3 scripts/download_models.py` (or `--all`) while the `ollama` container is up, then restart with `compose.offline.yaml`.
- **Voice Guard Blocking Generation**: Ensure `models/voices/tr_TR-commercial.onnx`, its `.json` config, and `LICENSE_APPROVED.txt` exist (created automatically by `download_models.py`). Non-commercial (CC BY-NC) voices are intentionally rejected.
- **Docker Compose Syntax Error on `!override` / `!reset`**: Upgrade Docker Compose to **v2.24.4 or newer**.
- **Port `7860` Already in Use**: Set a different `STUDIO_PORT` in `.env` or stop any host UI preview (`scripts/stop-local-ui.ps1`).
- **Single-Worker Queue**: Keep `studio` at `--workers 1` and a single replica; background job state is managed by an in-process worker pool.

---

## Project Structure

```text
local-ai-video-studio/
├── .github/workflows/       # GitHub Actions CI (unit tests, syntax, FFmpeg & Compose checks)
├── app/
│   ├── index.html           # Semantic zero-build Web UI shell
│   ├── static/              # Modular frontend assets (styles.css, i18n.js, app.js)
│   └── *.py                 # FastAPI backend, pipeline, creative & assistant modules
├── docker/                  # ComfyUI CUDA Dockerfile and Nginx reverse-proxy config
├── docs/assets/             # Rendered Web UI screenshots (dark & light themes)
├── prompts/                 # System prompts, templates, and curated educational facts
├── scripts/                 # Cross-platform startup, model downloader, and smoke-test scripts
├── tests/                   # Unit & integration tests (unittest)
├── workflows/               # Native ComfyUI API graphs (SD 1.5 & LTX-Video 2B FP8)
├── compose*.yaml            # Modular Docker Compose base & override profiles
├── .env.example             # Environment variable template
├── SOURCES_AND_LICENSES.md  # Detailed model checksums & third-party license audit
├── VERIFICATION.md          # Automated & reference GPU verification report
└── LICENSE                  # MIT License (application source code)
```

---

## License

The application source code in this repository is licensed under the **[MIT License](LICENSE)**.  
Third-party runtime dependencies (ComfyUI, Ollama, Piper, FFmpeg, PyTorch) and open-weights AI models (Qwen3, Qwen2.5-VL, DreamShaper 8, LTX-Video, Faster-Whisper, Piper voices) remain subject to their respective licenses—see [SOURCES_AND_LICENSES.md](SOURCES_AND_LICENSES.md) for full details.
