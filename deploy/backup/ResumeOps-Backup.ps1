# Started by the scheduled task "ResumeOps Data Backup" (Install-ResumeOpsBackup.ps1 registers it). Unlocks the
# repository key (DPAPI, this Windows account only) inside this process, runs resumeops_backup.py, and clears the key.
# Prints nothing secret.
$ErrorActionPreference = 'Stop'
$base = $PSScriptRoot
$py = Join-Path $env:USERPROFILE 'AI_Resume_Builder_v2_Windows\.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $py)) { $py = (Get-Command python.exe -ErrorAction Stop).Source }
$sec = (Get-Content -LiteralPath (Join-Path $base 'restic-key.dpapi') -Raw).Trim() | ConvertTo-SecureString
$b = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec)
try { $env:RESTIC_PASSWORD = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($b) }
finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($b) }
try {
    $env:PYTHONUTF8 = '1'
    & $py -I (Join-Path $base 'resumeops_backup.py')
    $code = $LASTEXITCODE
} finally { Remove-Item Env:\RESTIC_PASSWORD -ErrorAction Ignore }
exit $code
