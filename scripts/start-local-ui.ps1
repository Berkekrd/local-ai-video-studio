$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
if (!(Test-Path .venv/Scripts/python.exe)) { throw 'Önce Python sanal ortamını kurun; README bölümüne bakın.' }
# Preview mode: no model services or GPU acceleration are implied.
& .venv/Scripts/python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 7860 --workers 1
