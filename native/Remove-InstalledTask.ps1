param([Parameter(Mandatory=$true)][string]$InstallRoot)
$ErrorActionPreference='Stop'
$task=Get-ScheduledTask -TaskName 'VigilAI-DailyLegalLibrary' -ErrorAction SilentlyContinue
if($task -and ($task.Actions | Where-Object { $_.WorkingDirectory -eq $InstallRoot })) {
    Unregister-ScheduledTask -TaskName 'VigilAI-DailyLegalLibrary' -Confirm:$false
}
# Case data and provider-owned sign-in profiles are intentionally retained.
