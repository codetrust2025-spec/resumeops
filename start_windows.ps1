param([ValidatePattern('^[A-Za-z0-9][A-Za-z0-9._:/-]*$')][string]$Model = 'qwen2.5:7b')
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$env:Path = (Join-Path $PSScriptRoot '.venv\Scripts') + ';' + [Environment]::GetEnvironmentVariable('Path', 'User') + ';' + $env:Path
New-Item -ItemType Directory -Path 'logs' -Force | Out-Null
$log = Join-Path $PSScriptRoot 'logs\watcher.log'
$browserProfile = Join-Path $env:LOCALAPPDATA 'ResumeBuilderChrome'
$command = 'python -u -m resume_bot watch --inbox inbox --output output --model "' + $Model + '" --interval 30 --overleaf --browser-profile "' + $browserProfile + '" >> "' + $log + '" 2>&1'
function Test-Ollama {
    try {
        Invoke-RestMethod -Uri 'http://127.0.0.1:11434/api/tags' -TimeoutSec 5 | Out-Null
        return $true
    } catch {
        return $false
    }
}

# At boot nobody has signed in, so the Ollama tray app is not running. A machine-wide SYSTEM
# service -- scheduled task "TeleAutomation Ollama Service (rtx4060)" -- now owns `ollama serve`
# and starts at boot without a logon, so normally there is nothing to do here.
#
# Do NOT race it. At a cold boot this script's logon trigger and that service fire within the same
# second; on 26 Nov 2026 both saw a free port, the service's instance lost the bind race and exited
# 1 ("Only one usage of each socket address"), and a user-session server was left owning the port
# for the rest of the uptime. So wait for the service first and only start a server if it never
# arrives -- which keeps this project able to run on a machine where that task is absent.
# True when a machine-wide SYSTEM service owns `ollama serve`. The marker is a registry value
# because the service's scheduled task and its files are readable only by administrators, so this
# script -- running as a normal user -- cannot see them directly.
function Test-MachineOllamaService {
    try {
        $v = Get-ItemProperty -Path 'HKLM:\SOFTWARE\TeleAutomation' -Name 'OllamaServiceOwner' -ErrorAction Stop
        if (-not [string]::IsNullOrWhiteSpace($v.OllamaServiceOwner)) { return $true }
    } catch { }
    # Fallback marker, because writing under HKLM needs elevation and this script runs as a user.
    $marker = Join-Path $env:LOCALAPPDATA 'TeleAutomation\ollama-service-owner.txt'
    try { return ((Test-Path -LiteralPath $marker) -and
                  ((Get-Content -LiteralPath $marker -Raw) -match 'SYSTEM')) } catch { return $false }
}

# A log line that cannot be written (full disk, file locked) is dropped, never fatal.
function Write-Launcher([string]$text) {
    try { Add-Content -LiteralPath $log -Value ('{0:o} {1}' -f [DateTimeOffset]::Now, $text) -ErrorAction Stop } catch { }
}

function Start-OllamaIfNeeded {
    if (Test-Ollama) { return }
    for ($i = 0; $i -lt 30 -and -not (Test-Ollama); $i++) { Start-Sleep -Seconds 3 }
    if (Test-Ollama) {
        Write-Launcher 'Ollama answered while waiting for the machine service; not starting a second server'
        return
    }
    if (Test-MachineOllamaService) {
        # SYSTEM owns the server exclusively. Starting one here would bind the port as this user and
        # keep the service locked out for the rest of the uptime (26 Nov 2026), so never do it: the
        # service self-heals every 10 minutes and the watcher retries jobs until it answers.
        Write-Launcher 'Machine Ollama service is installed but not answering; NOT starting a competing server (SYSTEM owns it)'
        return
    }
    Write-Launcher 'No Ollama and no machine service; falling back to a local server'
    $candidates = @(
        (Join-Path $env:LOCALAPPDATA 'Programs\Ollama\ollama.exe'),
        (Join-Path $env:ProgramFiles 'Ollama\ollama.exe')
    )
    $command = Get-Command 'ollama.exe' -ErrorAction SilentlyContinue
    if ($command) { $candidates = @($command.Source) + $candidates }
    $exe = $candidates | Where-Object { $_ -and (Test-Path $_) } | Select-Object -First 1
    if (-not $exe) {
        Write-Launcher 'Ollama is not answering and ollama.exe was not found'
        return
    }
    Write-Launcher ('Ollama is not answering; starting {0} serve' -f $exe)
    Start-Process -FilePath $exe -ArgumentList 'serve' -WindowStyle Hidden `
        -RedirectStandardOutput (Join-Path $PSScriptRoot 'logs\ollama-serve.log') `
        -RedirectStandardError (Join-Path $PSScriptRoot 'logs\ollama-serve.error.log')
    for ($i = 0; $i -lt 30 -and -not (Test-Ollama); $i++) { Start-Sleep -Seconds 2 }
    $state = if (Test-Ollama) { 'Ollama is answering' } else { 'Ollama did not answer within 60 seconds' }
    Write-Launcher $state
}

# Nothing in the restart loop may end it. On 29 Nov 2026 the disk filled, the watcher crashed, and the next log
# write threw under ErrorActionPreference=Stop: this loop exited, the task ended, and no resume was prepared for days.
while ($true) {
    try {
        Start-OllamaIfNeeded
        if ((Test-Path $log) -and (Get-Item $log).Length -ge 5MB) {
            Move-Item $log ($log + '.previous') -Force
        }
        Write-Launcher 'Watcher starting'
        & cmd.exe /d /c $command
        Write-Launcher ('Watcher exited with code {0}; restarting in 30 seconds' -f $LASTEXITCODE)
    } catch {
        Write-Launcher ('Launcher error: {0}; restarting in 30 seconds' -f $_.Exception.Message)
    }
    Start-Sleep -Seconds 30
}
