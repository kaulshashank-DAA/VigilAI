$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$vigilPython = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $vigilPython)) {
    python -m venv .venv
    & $vigilPython -m pip install -r requirements.txt
    if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed.' }
}
Write-Host 'VigilAI: http://127.0.0.1:8765'
Write-Host 'Local single-user edition. Press Ctrl+C to stop.'
& $vigilPython -m uvicorn vigil.app:app --host 127.0.0.1 --port 8765
