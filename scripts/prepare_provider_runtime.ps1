param([string]$NodeExecutable=(Get-Command node.exe -ErrorAction Stop).Source)
$ErrorActionPreference='Stop'
$root=Split-Path $PSScriptRoot -Parent
$target=Join-Path $root 'dist\VigilAI-Native\provider-tools'
New-Item -ItemType Directory -Path $target -Force|Out-Null
& npm.cmd install --prefix $target --omit=dev @google/gemini-cli@0.71.1
if($LASTEXITCODE -ne 0){throw 'Official Gemini CLI download failed'}
Copy-Item -LiteralPath $NodeExecutable -Destination (Join-Path $target 'node.exe') -Force
$version=(& $NodeExecutable --version).Trim()
if($version -notmatch '^v\d+\.\d+\.\d+$'){throw 'Unexpected Node version'}
Invoke-WebRequest ('https://raw.githubusercontent.com/nodejs/node/'+$version+'/LICENSE') -OutFile (Join-Path $target 'NODE-LICENSE.txt')
@{node=$version;gemini='0.71.1';node_sha256=(Get-FileHash $NodeExecutable -Algorithm SHA256).Hash}|ConvertTo-Json|Set-Content -LiteralPath (Join-Path $target 'runtime-manifest.json') -Encoding utf8
