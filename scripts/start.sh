#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

DOWNLOAD_MODELS=0
DOWNLOAD_ALL=0
OFFLINE=0
FORCE_CPU=0

for arg in "$@"; do
  case "$arg" in
    --download-models) DOWNLOAD_MODELS=1 ;;
    --download-all) DOWNLOAD_MODELS=1; DOWNLOAD_ALL=1 ;;
    --offline) OFFLINE=1 ;;
    --cpu) FORCE_CPU=1 ;;
    *) echo "Kullanım: $0 [--download-models] [--download-all] [--offline] [--cpu]" >&2; exit 2 ;;
  esac
done

command -v docker >/dev/null 2>&1 || { echo "Docker kurulu değil." >&2; exit 1; }
docker info --format '{{.OSType}}' >/dev/null

[ -f .env ] || cp .env.example .env
mkdir -p outputs models/voices models/comfyui/checkpoints models/comfyui/text_encoders models/ollama data/workflows data/comfy-output

COMPOSE_FILES=(-f compose.yaml)
if [ "$FORCE_CPU" -eq 1 ] || ! command -v nvidia-smi >/dev/null 2>&1; then
  echo "NVIDIA GPU bulunamadı veya --cpu seçildi: CPU uyumlu ComfyUI profili kullanılıyor."
  COMPOSE_FILES+=(-f compose.cpu.yaml)
fi

docker compose "${COMPOSE_FILES[@]}" config --quiet

if [ "$DOWNLOAD_MODELS" -eq 1 ]; then
  docker compose "${COMPOSE_FILES[@]}" up -d --no-deps ollama
  if [ "$DOWNLOAD_ALL" -eq 1 ]; then
    python3 scripts/download_models.py --all
  else
    python3 scripts/download_models.py
  fi
  docker compose "${COMPOSE_FILES[@]}" pull web
  docker compose "${COMPOSE_FILES[@]}" build
fi

COMPOSE_FILES+=(-f compose.offline.yaml)
if [ "$OFFLINE" -eq 0 ]; then
  COMPOSE_FILES+=(-f compose.assistant.yaml)
fi

docker compose "${COMPOSE_FILES[@]}" up -d --no-build --pull never
echo "Arayüz hazır: http://127.0.0.1:${STUDIO_PORT:-7860}"
