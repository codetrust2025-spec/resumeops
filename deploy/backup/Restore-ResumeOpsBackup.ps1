# Restores a ResumeOps backup snapshot into an empty folder and compares it with the live files (restore_check.py).
# Nothing live is ever overwritten. Run from a normal PowerShell as the account that owns the project.
#
# Restore drill (restore into a scratch folder, compare, then delete the restored copy; changes nothing):
#     powershell -NoProfile -ExecutionPolicy Bypass -File $env:USERPROFILE\ResumeOpsBackup\Restore-ResumeOpsBackup.ps1 -Drill
# Drill on the OneDrive copy with the key from your password manager (proves both survive a lost laptop):
#     ... Restore-ResumeOpsBackup.ps1 -Drill -Repository $env:USERPROFILE\OneDrive\ResumeOpsBackup -AskKey
# After a Windows reset (docs/DISASTER_RECOVERY.md): stop the dashboard and watcher first, then restore and copy back
# only what the live side lacks:
#     ... Restore-ResumeOpsBackup.ps1 -Repository $env:USERPROFILE\OneDrive\ResumeOpsBackup -AskKey -Target C:\restore-resumeops -Apply
param(
    [string]$Repository = (Join-Path $env:USERPROFILE 'ResumeOpsBackup\repo'),
    [ValidatePattern('^(latest|[0-9a-f]{8,64})$')][string]$Snapshot = 'latest',
    [string]$Target,
    [switch]$AskKey,
    [switch]$Drill,
    [switch]$Apply
)
$ErrorActionPreference = 'Stop'
if ($Drill -and $Apply) { throw '-Drill restores into a scratch folder and deletes it afterwards; it never copies anything back.' }
$base = Join-Path $env:USERPROFILE 'ResumeOpsBackup'
$restic = Join-Path $base 'bin\restic.exe'
if (-not (Test-Path -LiteralPath $restic)) { $restic = (Get-Command restic.exe -ErrorAction Stop).Source }
$py = Join-Path $env:USERPROFILE 'AI_Resume_Builder_v2_Windows\.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $py)) { $py = (Get-Command python.exe -ErrorAction Stop).Source }
$check = Join-Path $PSScriptRoot 'restore_check.py'
if (-not (Test-Path -LiteralPath (Join-Path $Repository 'config'))) { throw "No backup repository at $Repository." }
if (-not $Target) {
    $Target = Join-Path ([IO.Path]::GetTempPath()) ('resumeops-restore-' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
}
# Absolute, so that its extended form below names the same folder.
$Target = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Target).TrimEnd('\')
# The restored copy is deeper than the live files: in %TEMP% a candidate's approvals\private-<hash>-<hash>\<file>.json
# reached 282 characters (19 Dec 2026). With Windows long paths off, a plain Remove-Item stops at the first such file
# and leaves the rest of the copy behind; the extended form (\\?\C:\...) reaches every file.
$extendedTarget = if ($Target.StartsWith('\\?\')) { $Target } elseif ($Target.StartsWith('\\')) { '\\?\UNC\' + $Target.Substring(2) } else { '\\?\' + $Target }
if ((Test-Path -LiteralPath $Target) -and @(Get-ChildItem -LiteralPath $Target -Force).Count) { throw "$Target is not empty." }
$homePath = $env:USERPROFILE.TrimEnd('\')
$subtree = '/' + $homePath.Substring(0, 1) + ($homePath.Substring(2) -replace '\\', '/')  # restic's name for C:\Users\<you>

$keyFile = Join-Path $base 'restic-key.dpapi'
if ($AskKey -or -not (Test-Path -LiteralPath $keyFile)) {
    $secure = Read-Host -AsSecureString 'Paste the backup key from your password manager (hidden), then press Enter'
} else {
    $secure = (Get-Content -LiteralPath $keyFile -Raw).Trim() | ConvertTo-SecureString
}
$snapshotFile = Join-Path ([IO.Path]::GetTempPath()) ('resumeops-snapshot-' + [guid]::NewGuid().ToString('N') + '.json')
$code = 1
try {
    $b = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
    try { $env:RESTIC_PASSWORD = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($b) }
    finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($b) }
    try {
        # --no-lock: reading never writes to the repository, so this is safe beside the hourly backup and on OneDrive.
        $listed = & $restic -r $Repository --no-cache --no-lock snapshots --json
        if ($LASTEXITCODE) { throw "restic could not open $Repository (exit $LASTEXITCODE): wrong key, or the folder is not fully downloaded." }
        $all = @($listed | ConvertFrom-Json) | Sort-Object time
        $entry = if ($Snapshot -eq 'latest') { $all | Select-Object -Last 1 } else { $all | Where-Object { $_.id.StartsWith($Snapshot) } | Select-Object -Last 1 }
        if (-not $entry) { throw "No snapshot $Snapshot in $Repository." }
        $entry | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $snapshotFile -Encoding utf8
        Write-Host "Restoring snapshot $($entry.short_id) ($($entry.time)) into $Target"
        & $restic -r $Repository --no-cache --no-lock restore "$($entry.id):$subtree" --target $Target --verify
        if ($LASTEXITCODE) { throw "restic restore failed (exit $LASTEXITCODE)." }
    } finally { Remove-Item Env:\RESTIC_PASSWORD -ErrorAction Ignore }
    $env:PYTHONUTF8 = '1'
    $arguments = @('-I', $check, $Target, $snapshotFile, '--home', $homePath)
    if ($Apply) { $arguments += '--apply' }
    & $py @arguments
    $code = $LASTEXITCODE
} finally {
    Remove-Item -LiteralPath $snapshotFile -ErrorAction Ignore
    if ($Drill -and (Test-Path -LiteralPath $Target)) {
        Remove-Item -LiteralPath $extendedTarget -Recurse -Force
        Write-Host "Deleted the restored copy $Target"
    }
}
exit $code
