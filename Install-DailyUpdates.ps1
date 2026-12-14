$ErrorActionPreference = 'Stop'
$vigilRoot = $PSScriptRoot
$vigilPython = Join-Path $vigilRoot '.venv\Scripts\pythonw.exe'
if (-not (Test-Path -LiteralPath $vigilPython)) { throw 'Run Start-VigilAI first to install the local environment.' }
if ((Get-TimeZone).Id -ne 'India Standard Time') { throw 'This installer expects India Standard Time. The computer time zone was not changed.' }
$vigilUser = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
$vigilAction = New-ScheduledTaskAction -Execute $vigilPython -Argument '-X utf8 -m vigil.updater' -WorkingDirectory $vigilRoot
$vigilDaily = New-ScheduledTaskTrigger -Daily -At '03:00'
$vigilLogon = New-ScheduledTaskTrigger -AtLogOn -User $vigilUser
$vigilSettings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Hours 12) -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 30)
$vigilPrincipal = New-ScheduledTaskPrincipal -UserId $vigilUser -LogonType Interactive -RunLevel Limited
Register-ScheduledTask -TaskName 'VigilAI-DailyLegalLibrary' -Action $vigilAction -Trigger @($vigilDaily,$vigilLogon) -Settings $vigilSettings -Principal $vigilPrincipal -Description 'Updates the local VigilAI legal library daily at 03:00 IST, with catch-up at sign-in. Logs and status are stored in G:\VIGILAI\data.' -Force | Out-Null
$vigilInfo = Get-ScheduledTaskInfo -TaskName 'VigilAI-DailyLegalLibrary'
$vigilTask = Get-ScheduledTask -TaskName 'VigilAI-DailyLegalLibrary'
$vigilRecord = [ordered]@{ task_name = $vigilTask.TaskName; state = [string]$vigilTask.State; timezone = 'Asia/Calcutta'; daily_time = '03:00'; catch_up = 'At sign-in and StartWhenAvailable'; next_run = $vigilInfo.NextRunTime.ToString('o'); installed_at = (Get-Date).ToString('o'); user = $vigilUser; requires_signed_in_user = $true }
$vigilRecord | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $vigilRoot 'data\schedule.json') -Encoding utf8
$vigilRecord | ConvertTo-Json
