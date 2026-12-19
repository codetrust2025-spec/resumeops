# Installs or updates the ResumeOps data backup from this folder (deploy\backup) into %USERPROFILE%\ResumeOpsBackup, and
# registers the "ResumeOps Data Backup" task (at sign-in and every hour while signed in). Run from a normal (not
# elevated) PowerShell as the account that owns the project:
#     powershell -NoProfile -ExecutionPolicy Bypass -File deploy\backup\Install-ResumeOpsBackup.ps1
#
# The repository stays on this laptop (ResumeOpsBackup\repo). No copy is kept elsewhere unless you ask for one with
# -Mirror <folder>: every backup then mirrors the encrypted repository there. The operator turned the OneDrive copy
# off on 19 Dec 2026; it is not required.
#
# It never replaces a backup repository or its key:
#   - An existing repository and key are kept; only the scripts and the task are updated (changed scripts are kept
#     as <name>.bak-<time>). An existing config.json is kept unless -Mirror is given.
#   - With -Mirror, and no local repository but a copy in that folder (after a Windows reset), it first copies the
#     copy back and asks for the key saved in your password manager, so the backup continues in the same repository.
#   - Only when there is no repository to keep does it create one, with a new key that you then save in your
#     password manager (it tells you how).
# Then it runs one backup and reports the result.
param([string]$Mirror)
$ErrorActionPreference = 'Stop'
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
if (([Security.Principal.WindowsPrincipal]::new($identity)).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    throw 'Run this from a normal (not elevated) PowerShell, as the account that owns the project.'
}
$base = Join-Path $env:USERPROFILE 'ResumeOpsBackup'
$repo = Join-Path $base 'repo'
$keyFile = Join-Path $base 'restic-key.dpapi'
New-Item -ItemType Directory -Force (Join-Path $base 'bin'), (Join-Path $base 'logs') | Out-Null

# 1. restic, the encrypted backup program.
$restic = Join-Path $base 'bin\restic.exe'
if (-not (Test-Path -LiteralPath $restic)) {
    $found = Get-Command restic.exe -ErrorAction SilentlyContinue
    if (-not $found) { throw 'restic is not installed. Run "winget install --id restic.restic -e", open a new PowerShell, and run this again.' }
    Copy-Item -LiteralPath $found.Source -Destination $restic
}

# 2. The scripts, from this commit.
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
foreach ($name in 'resumeops_backup.py', 'restore_check.py', 'ResumeOps-Backup.ps1', 'Restore-ResumeOpsBackup.ps1',
                  'Test-BackupKey.ps1') {
    $source = Join-Path $PSScriptRoot $name
    $target = Join-Path $base $name
    if ((Test-Path -LiteralPath $target) -and (Get-FileHash -LiteralPath $target).Hash -ne (Get-FileHash -LiteralPath $source).Hash) {
        Copy-Item -LiteralPath $target -Destination "$target.bak-$stamp"
    }
    Copy-Item -LiteralPath $source -Destination $target -Force
}
$config = Join-Path $base 'config.json'
if ($Mirror) {
    [IO.File]::WriteAllText($config, (@{ mirror = $Mirror } | ConvertTo-Json))
} elseif (-not (Test-Path -LiteralPath $config)) {
    [IO.File]::WriteAllText($config, '{}')  # no mirror: the repository stays on this laptop
}

# 3. The repository and its key (DPAPI: only this Windows account on this computer can unlock restic-key.dpapi).
function Use-Key([Security.SecureString]$Secure, [scriptblock]$Action) {
    $b = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($Secure)
    try { $env:RESTIC_PASSWORD = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($b) }
    finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($b) }
    try { & $Action } finally { Remove-Item Env:\RESTIC_PASSWORD -ErrorAction Ignore }
}
function Read-SavedKey {
    $secure = Read-Host -AsSecureString 'Paste the backup key from your password manager (hidden), then press Enter'
    Use-Key $secure { & $restic -r $repo --no-cache --no-lock cat config *> $null }
    if ($LASTEXITCODE) { throw 'That key does not open the backup repository. Nothing was saved.' }
    ConvertFrom-SecureString $secure | Set-Content -LiteralPath $keyFile -Encoding ascii
}
$newKey = $false
if (-not (Test-Path -LiteralPath (Join-Path $repo 'config'))) {
    if ((Test-Path -LiteralPath $repo) -and @(Get-ChildItem -LiteralPath $repo -Force).Count) {
        throw "$repo exists but is not a backup repository. Move it aside, then run this again."
    }
    if ($Mirror -and (Test-Path -LiteralPath (Join-Path $Mirror 'config'))) {
        Write-Host "No local repository. Copying the copy back from $Mirror (a cloud-synced folder must be fully"
        Write-Host 'downloaded first).'
        robocopy $Mirror $repo /E /R:2 /W:5 /NP /NFL /NDL | Out-Null
        if ($LASTEXITCODE -ge 8) { throw "Copying $Mirror failed (robocopy $LASTEXITCODE)." }
        Read-SavedKey
    } else {
        Write-Host "No backup repository at $repo$(if ($Mirror) { " or $Mirror" }): creating one with a new key."
        $bytes = New-Object byte[] 32
        [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
        $secure = ConvertTo-SecureString ([Convert]::ToBase64String($bytes)) -AsPlainText -Force
        [Array]::Clear($bytes, 0, $bytes.Length)
        Use-Key $secure { & $restic -r $repo --no-cache init *> $null }
        if ($LASTEXITCODE) { throw 'restic could not create the repository.' }
        ConvertFrom-SecureString $secure | Set-Content -LiteralPath $keyFile -Encoding ascii
        $newKey = $true
    }
} elseif (-not (Test-Path -LiteralPath $keyFile)) {
    Read-SavedKey
}

# 4. The task: at sign-in and every hour while signed in.
$taskName = 'ResumeOps Data Backup'
$action = New-ScheduledTaskAction -Execute 'conhost.exe' -WorkingDirectory $base -Argument (
    '--headless powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File "' + (Join-Path $base 'ResumeOps-Backup.ps1') + '"')
$triggers = @((New-ScheduledTaskTrigger -AtLogOn -User $identity.Name),
              (New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(5) -RepetitionInterval (New-TimeSpan -Hours 1)))
$principal = New-ScheduledTaskPrincipal -UserId $identity.Name -LogonType Interactive -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Hours 2)
Register-ScheduledTask -TaskName $taskName -Action $action -Trigger $triggers -Principal $principal -Settings $settings -Force | Out-Null

# 5. One backup now.
$started = Get-Date
Start-ScheduledTask -TaskName $taskName
do {
    Start-Sleep -Seconds 5
    $info = Get-ScheduledTaskInfo -TaskName $taskName
} while (((Get-ScheduledTask -TaskName $taskName).State -eq 'Running' -or $info.LastRunTime -lt $started.AddSeconds(-5)) -and
         (Get-Date) -lt $started.AddMinutes(30))
$status = Get-Content -LiteralPath (Join-Path $base 'status.json') -Raw | ConvertFrom-Json
if ($status.last_error -or $info.LastTaskResult -ne 0) {
    throw "The backup failed (task result $($info.LastTaskResult)): $($status.last_error). See $base\logs\backup.log."
}
$mirrored = (Get-Content -LiteralPath $config -Raw | ConvertFrom-Json).mirror
$where = if ($mirrored) { "kept in $repo and mirrored to $mirrored" } else { "kept in $repo (no copy elsewhere)" }
Write-Host "Backup OK: snapshot $($status.snapshot) at $($status.last_success_text), $where." -ForegroundColor Green
if ($newKey) {
    Write-Host ''
    Write-Host 'SAVE THE NEW BACKUP KEY NOW. Without it the backup cannot be restored after a reset or on another computer.' -ForegroundColor Yellow
    Write-Host 'From your own PowerShell (not inside an AI session), this puts it on the clipboard without showing it:'
    Write-Host '    $s = (Get-Content $env:USERPROFILE\ResumeOpsBackup\restic-key.dpapi -Raw).Trim() | ConvertTo-SecureString'
    Write-Host '    [Runtime.InteropServices.Marshal]::PtrToStringBSTR([Runtime.InteropServices.Marshal]::SecureStringToBSTR($s)) | Set-Clipboard'
    Write-Host 'Paste it into your password manager, clear the clipboard (Win+V), then check it with Test-BackupKey.ps1.'
}
