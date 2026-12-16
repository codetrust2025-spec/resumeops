<#
.SYNOPSIS
  Install or update the ResumeOps release pipeline (AGENTS.md, step 4) on the RTX laptop.

.DESCRIPTION
  Copies stage.py, auto_deploy.py and Invoke-Restic.ps1 from this folder into
  C:\Users\codet\ResumeOpsDashboard\deploy (with pending\, logs\, history\ and work\), then registers the
  scheduled task "ResumeOps Auto Deploy". The task runs auto_deploy.py every minute with the dashboard's Python;
  it does nothing until stage.py puts a release in pending\.

  The task runs as you, only while you are signed in (the way agents ship from this laptop). That is what lets it
  read the backup key (DPAPI) and use your signed-in GitHub CLI, and it needs neither administrator rights nor
  your password. Run this from a normal PowerShell; re-run it to update the pipeline after a change to deploy\:
  that copies the three files and leaves the task alone when it is already registered as required (the task is
  registered only when it is missing or differs). Refused while a release is pending, so a running deploy is never
  replaced.

  Uninstall: Unregister-ScheduledTask -TaskName 'ResumeOps Auto Deploy' -Confirm:$false
#>
param([string]$Dashboard = (Join-Path $env:USERPROFILE 'ResumeOpsDashboard'))
$ErrorActionPreference = 'Stop'
$taskName = 'ResumeOps Auto Deploy'
$target = Join-Path $Dashboard 'deploy'
$python = Join-Path $Dashboard '.venv\Scripts\pythonw.exe'
foreach ($required in $python, (Join-Path $Dashboard 'dashboard_supervisor.py'),
                      (Join-Path $Dashboard 'dashboard-config.json'), (Join-Path $Dashboard 'release-state.json')) {
    if (-not (Test-Path -LiteralPath $required)) { throw "Not a ResumeOps dashboard folder: $required is missing." }
}
foreach ($folder in 'pending', 'logs', 'history', 'work') {
    New-Item -ItemType Directory -Force -Path (Join-Path $target $folder) | Out-Null
}
$pending = @(Get-ChildItem -LiteralPath (Join-Path $target 'pending') -Filter '*.json')
if ($pending.Count) {
    throw "A release is pending ($($pending[0].Name)). Install after its log ends with a RESULT line."
}
foreach ($file in 'auto_deploy.py', 'stage.py', 'Invoke-Restic.ps1') {
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot $file) -Destination (Join-Path $target $file) -Force
}

$account = [Security.Principal.WindowsIdentity]::GetCurrent().Name
$argument = '"' + (Join-Path $target 'auto_deploy.py') + '"'
# An update of deploy\ changes only the three files: a task already registered as below is left as it is.
$existing = Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue
if ($existing) {
    $current = @($existing.Actions)[0]
    $repeat = @($existing.Triggers)[0]
    $registered = @($existing.Actions).Count -eq 1 -and @($existing.Triggers).Count -eq 1 -and
        $current.Execute -eq $python -and $current.Arguments -eq $argument -and $current.WorkingDirectory -eq $target -and
        $repeat.Enabled -and $repeat.Repetition.Interval -eq 'PT1M' -and -not $repeat.Repetition.Duration -and
        ($existing.Principal.UserId -split '\\')[-1] -eq ($account -split '\\')[-1] -and
        "$($existing.Principal.LogonType)" -eq 'Interactive' -and "$($existing.Principal.RunLevel)" -eq 'Limited' -and
        $existing.Settings.ExecutionTimeLimit -eq 'PT8H' -and "$($existing.Settings.MultipleInstances)" -eq 'IgnoreNew' -and
        $existing.Settings.StartWhenAvailable -and -not $existing.Settings.DisallowStartIfOnBatteries -and
        -not $existing.Settings.StopIfGoingOnBatteries -and $existing.Settings.Enabled -and "$($existing.State)" -ne 'Disabled'
    if ($registered) {
        Write-Host "Updated the release pipeline in $target; '$taskName' was already registered as required and is unchanged."
        Get-ScheduledTask -TaskName $taskName | Format-Table TaskName, State
        return
    }
}
$action = New-ScheduledTaskAction -Execute $python -WorkingDirectory $target -Argument $argument
$trigger = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes 1)
$principal = New-ScheduledTaskPrincipal -UserId $account -LogonType Interactive -RunLevel Limited
# Longest deploy: CI 90 min + backup 45 + watcher restart 60 + acceptance 80 + the rest. A run cut off by this limit
# is reported as interrupted on the next run, never resumed.
$settings = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Hours 8) `
    -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
Register-ScheduledTask -TaskName $taskName -Action $action -Trigger $trigger -Principal $principal `
    -Settings $settings -Description 'Deploys the release staged by deploy\stage.py (AGENTS.md step 4).' -Force | Out-Null
Write-Host "Installed the release pipeline in $target and registered '$taskName' (every minute while you are signed in)."
Write-Host "Stage a merged commit: Set-Location '$target'; & <python> stage.py <full sha> <pull request number>"
Get-ScheduledTask -TaskName $taskName | Format-Table TaskName, State
