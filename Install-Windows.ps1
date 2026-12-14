param(
    [string]$InstallDirectory = (Join-Path $env:LOCALAPPDATA 'Programs\VigilAI'),
    [string]$DataDirectory = (Join-Path $env:LOCALAPPDATA 'VigilAI\data'),
    [switch]$SkipSchedule
)
$ErrorActionPreference = 'Stop'
$bundle = Join-Path $PSScriptRoot 'dist\VigilAI'
if (-not (Test-Path -LiteralPath (Join-Path $bundle 'VigilAI.exe'))) { throw 'Build the application first, or extract the complete Windows release ZIP.' }
$target = [IO.Path]::GetFullPath($InstallDirectory)
$source = [IO.Path]::GetFullPath($bundle)
$data = [IO.Path]::GetFullPath($DataDirectory)
if ($target -eq $source -or $target.StartsWith($source + '\', [StringComparison]::OrdinalIgnoreCase)) { throw 'Installation must be outside the release bundle.' }
if ($data -eq $target -or $data.StartsWith($target + '\', [StringComparison]::OrdinalIgnoreCase)) { throw 'Keep data outside the installed application folder.' }
if (Test-Path -LiteralPath $target) { throw 'Destination already exists. Stop VigilAI and choose a new version folder; existing files will not be overwritten.' }
New-Item -ItemType Directory -Path $target -Force | Out-Null
Copy-Item -Path (Join-Path $bundle '*') -Destination $target -Recurse
@{data_directory=$data} | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $target 'desktop-config.json') -Encoding utf8
$exe = Join-Path $target 'VigilAI.exe'
$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut((Join-Path ([Environment]::GetFolderPath('Desktop')) 'VigilAI.lnk'))
$shortcut.TargetPath=$exe
$shortcut.WorkingDirectory=$target
$shortcut.Save()
if (-not $SkipSchedule) {
    if ((Get-TimeZone).Id -ne 'India Standard Time') { throw 'App installed. Daily task needs India Standard Time; configure it manually for your timezone.' }
    $user = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
    # Hidden scheduled invocation; updates are logged inside the data directory.
    $helper = Join-Path $target 'DailyUpdate.ps1'
    '$job = Start-Process -FilePath (Join-Path $PSScriptRoot ''VigilAI.exe'') -ArgumentList ''--update'' -WindowStyle Hidden -Wait -PassThru; exit $job.ExitCode' | Set-Content -LiteralPath $helper -Encoding utf8
    $action = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument ('-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File "' + $helper + '"') -WorkingDirectory $target
    $triggers = @((New-ScheduledTaskTrigger -Daily -At '03:00'), (New-ScheduledTaskTrigger -AtLogOn -User $user))
    $settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Hours 12)
    $principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited
    Register-ScheduledTask -TaskName 'VigilAI-DailyLegalLibrary' -Action $action -Trigger $triggers -Settings $settings -Principal $principal -Force | Out-Null
}
Write-Host "Installed: $exe"
Write-Host "Data: $data"
Write-Host 'Open the VigilAI desktop shortcut. First launch asks for a private local password.'
