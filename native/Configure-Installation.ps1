param([Parameter(Mandatory=$true)][string]$InstallRoot,[Parameter(Mandatory=$true)][string]$DataDirectory)
$ErrorActionPreference='Stop'
$data=[IO.Path]::GetFullPath($DataDirectory)
$app=[IO.Path]::GetFullPath($InstallRoot)
if ($data -eq $app -or $data.StartsWith($app+'\',[StringComparison]::OrdinalIgnoreCase)) { throw 'Choose a data folder outside the application installation.' }
New-Item -ItemType Directory -Path $data -Force | Out-Null
$config=@{data_directory=$data}|ConvertTo-Json
$config|Set-Content -LiteralPath (Join-Path $app 'desktop-config.json') -Encoding utf8
$config|Set-Content -LiteralPath (Join-Path $app 'backend\desktop-config.json') -Encoding utf8
$user=[System.Security.Principal.WindowsIdentity]::GetCurrent().Name
$helper=Join-Path $app 'DailyUpdate.ps1'
'$job=Start-Process -FilePath (Join-Path $PSScriptRoot ''backend\VigilAI.exe'') -ArgumentList ''--update'' -WindowStyle Hidden -Wait -PassThru; exit $job.ExitCode'|Set-Content -LiteralPath $helper -Encoding utf8
if ((Get-TimeZone).Id -ne 'India Standard Time') { throw 'Application configured. Set the daily update task manually for 03:00 IST in your computer timezone.' }
$action=New-ScheduledTaskAction -Execute 'powershell.exe' -Argument ('-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File "'+$helper+'"') -WorkingDirectory $app
$triggers=@((New-ScheduledTaskTrigger -Daily -At '03:00'),(New-ScheduledTaskTrigger -AtLogOn -User $user))
$settings=New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Hours 12)
$principal=New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited
Register-ScheduledTask -TaskName 'VigilAI-DailyLegalLibrary' -Action $action -Trigger $triggers -Settings $settings -Principal $principal -Force|Out-Null
@{task_name='VigilAI-DailyLegalLibrary';state='Ready';daily_time='03:00';timezone='Asia/Calcutta';requires_signed_in_user=$true;installed_at=(Get-Date).ToString('o')}|ConvertTo-Json|Set-Content -LiteralPath (Join-Path $data 'schedule.json') -Encoding utf8
