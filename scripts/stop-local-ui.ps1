$ErrorActionPreference = 'Stop'
$studioRoot = (Resolve-Path (Split-Path $PSScriptRoot -Parent)).Path
Get-CimInstance Win32_Process -Filter "name = 'python.exe'" | Where-Object {
    $_.CommandLine -like "*$studioRoot\.venv\Scripts\python.exe*" -and
    $_.CommandLine -like '*-m uvicorn app.main:app --host 127.0.0.1 --port 7860*'
} | ForEach-Object { Stop-Process -Id $_.ProcessId -ErrorAction SilentlyContinue }
