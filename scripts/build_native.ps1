param([string]$Dotnet='dotnet',[string]$Iscc='iscc')
$ErrorActionPreference='Stop'
$root=Split-Path $PSScriptRoot -Parent
Set-Location -LiteralPath $root
$env:DOTNET_CLI_TELEMETRY_OPTOUT='1'
& .venv\Scripts\python.exe -m PyInstaller --noconfirm VigilAI.spec
if($LASTEXITCODE -ne 0){throw 'Backend build failed'}
& $Dotnet publish native\VigilAI.Native.csproj -c Release -p:Platform=x64 -o dist\VigilAI-Native
if($LASTEXITCODE -ne 0){throw 'Native build failed'}
$backend=Join-Path $root 'dist\VigilAI-Native\backend'
New-Item -ItemType Directory -Path $backend -Force|Out-Null
Copy-Item -Path dist\VigilAI\* -Destination $backend -Recurse -Force
if(-not (Test-Path -LiteralPath dist\VigilAI-Native\provider-tools\node.exe)){throw 'Run scripts/prepare_provider_runtime.ps1 before packaging'}
& $Iscc native\installer.iss
if($LASTEXITCODE -ne 0){throw 'Installer build failed'}
Get-FileHash releases\VigilAI-Setup-0.2.5-x64.exe -Algorithm SHA256
