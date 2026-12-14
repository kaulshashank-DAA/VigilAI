param([switch]$Refresh, [switch]$DownloadAllActPdfs)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$vigilPython = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
& $vigilPython -X utf8 -m vigil.corpus constitution
if ($LASTEXITCODE -ne 0) { throw 'Constitution import failed.' }
if ($Refresh) { & $vigilPython -X utf8 -m vigil.corpus catalogue --refresh } else { & $vigilPython -X utf8 -m vigil.corpus catalogue }
if ($LASTEXITCODE -ne 0) { throw 'Catalogue sync failed.' }
& $vigilPython -X utf8 -m scripts.import_priority
if ($DownloadAllActPdfs) { & $vigilPython -X utf8 -m vigil.corpus acts }
& $vigilPython -X utf8 -m vigil.corpus report
