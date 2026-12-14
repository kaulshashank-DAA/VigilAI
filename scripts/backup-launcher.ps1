param([switch]$Restore)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path $PSScriptRoot -Parent
Set-Location -LiteralPath $projectRoot
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
if ($Restore) {
    $backupPath = Read-Host 'Full path of the encrypted .vigilbak file'
    $recoveryPath = Join-Path $projectRoot "recovered\$stamp"
    & "$projectRoot\.venv\Scripts\python.exe" scripts/backup.py restore $backupPath --destination $recoveryPath
} else {
    $backupPath = Join-Path $projectRoot "backups\vigilai-$stamp.vigilbak"
    & "$projectRoot\.venv\Scripts\python.exe" scripts/backup.py create $backupPath
}
if ($LASTEXITCODE -ne 0) { throw 'Backup or recovery did not complete. Read the error above.' }
