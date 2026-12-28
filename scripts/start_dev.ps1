# Start AgentProof Backend & Frontend on Windows PowerShell
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$env:Path = "C:\Users\gowth\.local\bin;" + $env:Path

Write-Host "Starting AgentProof Backend on http://127.0.0.1:8000 ..."
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$root\backend'; uv run uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload"

Write-Host "Starting AgentProof Frontend on http://127.0.0.1:3000 ..."
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$root\frontend'; pnpm dev"
