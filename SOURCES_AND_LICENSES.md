# Sources and License Audit

This document records the upstream sources, verified checksums, and license decisions for all models and runtime dependencies used by **Local AI Video Studio**. Third-party model weights and runtime packages remain governed by their own licenses, separate from the repository's [MIT License](LICENSE). Retain all upstream license notices when redistributing container images or bundled artifacts.

## AI Models & Voices

| Component | Upstream Source | License & Selection Decision |
| :--- | :--- | :--- |
| **Script & Safety LLM (Default)** | [Qwen3-4B](https://huggingface.co/Qwen/Qwen3-4B) · [Ollama Q4_K_M](https://ollama.com/library/qwen3:4b) | **Apache-2.0** (commercial use permitted). Runs on CPU (`num_gpu: 0`, thinking mode disabled). Replaced earlier Apache-2.0 `qwen2.5:1.5b` tests due to stronger structured JSON and safety-review fidelity. `qwen-research`-licensed 3B variants were intentionally excluded. |
| **Scene Image Checkpoint (Default)** | [Lykon/DreamShaper](https://huggingface.co/Lykon/DreamShaper) · [Model Card](https://civitai.com/models/4384?modelVersionId=128713) · [Metadata API](https://civitai.com/api/v1/models/4384) | **DreamShaper 8 (SD 1.5)** · `2,132,625,894` bytes · SHA256 `879db523c30d3b9017143d56705015e15a2cb5628762c11d086fed9538abd7fd`. Publisher metadata explicitly allows commercial `Image` generation; weights are excluded from Git. The publisher's [Diffusers card](https://huggingface.co/Lykon/dreamshaper-8) references **CreativeML OpenRAIL-M**; base model use restrictions remain in effect. |
| **Baseline Image Benchmark** | [Stable Diffusion v1.5](https://huggingface.co/stable-diffusion-v1-5/stable-diffusion-v1-5) · [License](https://huggingface.co/stable-diffusion-v1-5/stable-diffusion-v1-5/blob/main/LICENSE) | **CreativeML OpenRAIL-M**. Used during initial GPU smoke tests; superseded as default by DreamShaper 8 for better character and illustration consistency. |
| **Local AI Motion Video (Optional)** | [Lightricks/LTX-Video](https://huggingface.co/Lightricks/LTX-Video) (`ltxv-2b-0.9.8-distilled-fp8.safetensors`) + [T5-XXL FP8](https://huggingface.co/Comfy-Org/mochi_preview_repackaged) | **LTX-Video Open Weights License** + **Apache-2.0** (T5-XXL). Installed explicitly via `scripts/download_models.py --video` or `scripts/install_video_models.py` with upstream LFS SHA256 verification. Uses native ComfyUI `v0.3.76` core nodes with zero custom node dependencies. |
| **Reference Vision Model (Optional)** | [Qwen2.5-VL-3B](https://ollama.com/library/qwen2.5vl:3b) | **Apache-2.0**. Runs on CPU via Ollama to extract visual profiles (`character_prompt`, `style_prompt`, `avoid_prompt`) from local MP4 or reference Reel keyframes. |
| **Offline Speech-to-Text (Optional)** | [Systran/faster-whisper-small](https://huggingface.co/Systran/faster-whisper-small) | **MIT** (Whisper + CTranslate2). Downloaded via `scripts/download_models.py --whisper` into `outputs/assistant-models/` for fully offline audio transcription. |
| **Turkish Piper Voice (Default)** | [ilkeraktuna/piper-tts-tr-ilkiz-medium](https://huggingface.co/ilkeraktuna/piper-tts-tr-ilkiz-medium) (rev `ecf42bcc271974d000542f5868d81bbcf4e4ec0f`) | **MIT** (declared in publisher `MODEL_CARD.md`, commercial use permitted). `63,516,174`-byte ONNX model verified against SHA256 `c8dbe6ea87210f2a4132efd53aaf6d548f187c756ca656dd7a20e8b251dd14c7`. Note: training dataset and base voice lineage are not documented by the publisher; `models/voices/LICENSE_APPROVED.txt` records the published license verification rather than an independent dataset audit. |
| **DFKI Turkish Piper (Rejected)** | [Model Card](https://huggingface.co/rhasspy/piper-voices/blob/main/tr/tr_TR/dfki/medium/MODEL_CARD) | **CC BY-NC-SA 4.0** dataset (non-commercial). **Intentionally rejected** and never downloaded automatically. |
| **Fettah / Fahrettin Turkish Piper (Rejected)** | [Removal Commit](https://huggingface.co/rhasspy/piper-voices/commit/b145f2ac26522d6a2ccde0164b7b0e48b1e3199c) | Withdrawn upstream at contributors' request. **Not selected** and never fetched from historical commits or third-party mirrors. |

## Core Runtime & Infrastructure Dependencies

| Component | Upstream Repository / Docs | License | Notes |
| :--- | :--- | :--- | :--- |
| **ComfyUI** | [comfyanonymous/ComfyUI](https://github.com/comfyanonymous/ComfyUI) (`v0.3.76`) | **GPL-3.0** | Vanilla core installation; no third-party custom nodes. |
| **Ollama** | [ollama/ollama](https://github.com/ollama/ollama) (`ollama/ollama:0.13.5`) | **MIT** | Cloud features disabled (`OLLAMA_NO_CLOUD=1`); model licenses apply separately. |
| **Piper TTS Engine** | [OHF-Voice/piper1-gpl](https://github.com/OHF-Voice/piper1-gpl) (`piper-tts==1.3.0`) | **GPL-3.0** | Voice model licenses apply separately. |
| **FFmpeg** | [ffmpeg.org/legal.html](https://ffmpeg.org/legal.html) (Debian Bookworm package) | **LGPL / GPL** | Debian builds linked with `libx264` carry GPL obligations if binaries are redistributed. |
| **Nginx** | `nginx:1.28-alpine` | **2-Clause BSD** | Localhost-only reverse proxy (`127.0.0.1:7860`). |
| **Python Web & ML Libraries** | FastAPI (**MIT**), Uvicorn (**BSD**), Requests (**Apache-2.0**), PyTorch (**BSD-style**), DejaVu Fonts | Permissive / upstream | Retain package license notices when redistributing container images. |
| **Docker Desktop / WSL 2** | [Docker Terms](https://docs.docker.com/desktop/setup/install/windows-install/) · [WSL Releases](https://github.com/microsoft/WSL/releases) | Commercial / MSFT | Users evaluate Docker Desktop terms independently; no account login or auto-accept flags are used. |

This audit does not automatically accept terms of service for any third-party software or model.
