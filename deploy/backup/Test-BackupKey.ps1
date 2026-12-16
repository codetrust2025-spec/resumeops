# Checks that the backup key saved in your password manager opens the ResumeOps backup. Run it from your own Windows
# Terminal (not inside an AI session):
#     powershell -ExecutionPolicy Bypass -File $env:USERPROFILE\ResumeOpsBackup\Test-BackupKey.ps1
# It asks for the key without showing it, tries it on the OneDrive copy (read-only, no lock), and prints only whether
# it worked and how many snapshots it can see. The key is never printed, saved or sent anywhere.
param([string]$Repository = (Join-Path $env:USERPROFILE 'OneDrive\ResumeOpsBackup'))
$ErrorActionPreference = 'Stop'
$restic = Join-Path $env:USERPROFILE 'ResumeOpsBackup\bin\restic.exe'
if (-not (Test-Path -LiteralPath (Join-Path $Repository 'config'))) {
    Write-Host "No backup repository at $Repository" -ForegroundColor Red; exit 2
}
$secure = Read-Host -AsSecureString 'Paste the backup key from your password manager (hidden), then press Enter'
$b = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
try { $env:RESTIC_PASSWORD = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($b) }
finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($b) }
try {
    if (-not $env:RESTIC_PASSWORD) { Write-Host 'No key entered.' -ForegroundColor Red; exit 2 }
    $json = & $restic -r $Repository --no-cache --no-lock snapshots --json 2>$null
    $code = $LASTEXITCODE
} finally { Remove-Item Env:\RESTIC_PASSWORD -ErrorAction Ignore }

if ($code -eq 0) {
    $snaps = @($json | ConvertFrom-Json)
    $latest = $snaps | Sort-Object time | Select-Object -Last 1
    Write-Host "KEY OK: it opens the OneDrive backup ($($snaps.Count) snapshots, latest $($latest.short_id) at $($latest.time))." -ForegroundColor Green
} elseif ($code -eq 12) {
    Write-Host 'WRONG KEY: this is not the backup key (docs/DISASTER_RECOVERY.md, "The key").' -ForegroundColor Red
} else {
    Write-Host "Could not read the backup (restic exit $code). If OneDrive shows the folder as online-only, open it once so it downloads, then retry." -ForegroundColor Yellow
}
Write-Host 'Clear the clipboard afterwards: press Win+V and delete the entry.'
exit $code
