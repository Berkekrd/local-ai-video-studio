#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

mkdir -p data
COMPOSE_FILES=(-f compose.yaml)
HAS_GPU=1
if ! command -v nvidia-smi >/dev/null 2>&1; then
  HAS_GPU=0
  COMPOSE_FILES+=(-f compose.cpu.yaml)
fi

docker compose "${COMPOSE_FILES[@]}" config --quiet

if [ "$HAS_GPU" -eq 1 ]; then
  docker compose "${COMPOSE_FILES[@]}" run --rm --no-deps comfyui nvidia-smi | tee data/gpu-container.txt
  docker compose "${COMPOSE_FILES[@]}" run --rm --no-deps comfyui python -c 'import torch; assert torch.cuda.is_available(); print(torch.cuda.get_device_name(0)); x=torch.ones(64, device="cuda"); print(x.sum().item())'
else
  echo "CPU modunda doğrulanıyor (NVIDIA GPU yok)."
fi

docker compose "${COMPOSE_FILES[@]}" exec -T studio python -m app.smoke
