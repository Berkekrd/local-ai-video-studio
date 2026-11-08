$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
New-Item -ItemType Directory -Force data | Out-Null
docker compose config --quiet
if ($LASTEXITCODE -ne 0) { throw 'Compose yapılandırması geçersiz' }
docker compose run --rm --no-deps comfyui nvidia-smi | Tee-Object data/gpu-container.txt
if ($LASTEXITCODE -ne 0) { throw 'Konteyner GPU testi başarısız' }
docker compose run --rm --no-deps comfyui python -c 'import torch; assert torch.cuda.is_available(); print(torch.cuda.get_device_name(0)); x=torch.ones(64, device="cuda"); print(x.sum().item())'
if ($LASTEXITCODE -ne 0) { throw 'CUDA hesaplama testi başarısız' }
docker compose exec -T studio python -m app.smoke
if ($LASTEXITCODE -ne 0) { throw 'Görsel/ses/MP4 testi başarısız; hata mesajını inceleyin' }
