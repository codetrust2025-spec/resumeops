# Read-only access to the ResumeOps backup repository for the release pipeline (deploy\auto_deploy.py): lists one
# snapshot, or the files in it, as JSON. Nothing else is allowed here: no backup, forget, prune or restore.
# Unlocks the repository key the way ResumeOps-Backup.ps1 does (DPAPI, this Windows account only), inside this
# process only, and clears it afterwards. Prints nothing secret.
param(
    [Parameter(Mandatory = $true)][ValidateSet('snapshots', 'ls')][string]$Command,
    [Parameter(Mandatory = $true)][ValidatePattern('^[0-9a-f]{8,64}$')][string]$Snapshot,
    [string]$BackupHome = (Join-Path $env:USERPROFILE 'ResumeOpsBackup')
)
$ErrorActionPreference = 'Stop'
$restic = Join-Path $BackupHome 'bin\restic.exe'
$repository = Join-Path $BackupHome 'repo'
$sec = (Get-Content -LiteralPath (Join-Path $BackupHome 'restic-key.dpapi') -Raw).Trim() | ConvertTo-SecureString
$b = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec)
try { $env:RESTIC_PASSWORD = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($b) }
finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($b) }
try {
    & $restic -r $repository --no-cache $Command --json $Snapshot
    $code = $LASTEXITCODE
} finally { Remove-Item Env:\RESTIC_PASSWORD -ErrorAction Ignore }
exit $code
