param([switch]$DownloadModels, [switch]$DownloadAll, [switch]$Offline, [switch]$Cpu)
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
$dockerCommand = Get-Command docker -ErrorAction SilentlyContinue
$dockerExe = if ($dockerCommand) { $dockerCommand.Source } else { 'C:\Program Files\Docker\Docker\resources\bin\docker.exe' }
if (!(Test-Path $dockerExe)) { throw 'Docker Desktop kurulu değil; README bölümüne bakın.' }
$env:PATH = "$(Split-Path $dockerExe);$env:PATH"
& $dockerExe info --format '{{.OSType}}'
if ($LASTEXITCODE -ne 0) { throw 'Docker motoru çalışmıyor. Windows yeniden başlatma ve Docker Desktop ekranını kontrol edin.' }
if (!(Test-Path .env)) { Copy-Item .env.example .env }
foreach ($dir in @('outputs','models/voices','models/comfyui/checkpoints','models/comfyui/text_encoders','models/ollama','data/workflows','data/comfy-output')) {
    New-Item -ItemType Directory -Force $dir | Out-Null
}
$baseCompose = @('-f','compose.yaml')
if ($Cpu) { $baseCompose += @('-f','compose.cpu.yaml') }
& $dockerExe compose @baseCompose config --quiet
if ($LASTEXITCODE -ne 0) { throw 'Compose yapılandırması geçersiz.' }
if ($DownloadModels -or $DownloadAll) {
    & $dockerExe compose @baseCompose up -d --no-deps ollama
    if ($LASTEXITCODE -ne 0) { throw 'Ollama kurulumu başarısız; docker compose logs komutunu inceleyin.' }
    if ($DownloadAll) {
        python scripts/download_models.py --all
    } else {
        python scripts/download_models.py
    }
    if ($LASTEXITCODE -ne 0) { throw 'Model kurulumu tamamlanamadı.' }
    & $dockerExe compose @baseCompose pull web
    if ($LASTEXITCODE -ne 0) { throw 'Yerel web geçidi imajı indirilemedi.' }
    & $dockerExe compose @baseCompose build
    if ($LASTEXITCODE -ne 0) { throw 'Konteyner imajları kurulamadı.' }
}
$studioCompose = $baseCompose + @('-f','compose.offline.yaml')
if (!$Offline) { $studioCompose += @('-f','compose.assistant.yaml') }
& $dockerExe compose @studioCompose up -d --no-build --pull never
if ($LASTEXITCODE -ne 0) { throw 'Çevrimdışı servisler başlatılamadı.' }
Write-Host 'Arayüz: http://127.0.0.1:7860 — gerçek GPU/medya testi: powershell -File scripts/verify.ps1'
if (!(Test-Path models/voices/LICENSE_APPROVED.txt)) { Write-Warning 'Ticari izinli Türkçe Piper sesi sağlanmadı; medya üretimi engelli.' }
