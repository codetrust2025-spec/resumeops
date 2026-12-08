# Runs the Cloudflare tunnel "resumeops-rtx" (resumeops.tech -> http://127.0.0.1:8765) as a Windows service that
# starts at boot without anyone signing in. Used after a Windows reset or on a new laptop (docs/DISASTER_RECOVERY.md).
# Run in an elevated Windows PowerShell:
#     powershell -NoProfile -ExecutionPolicy Bypass -File deploy\Install-ResumeOpsTunnel.ps1
#  1. Takes the tunnel token from %USERPROFILE%\.cloudflared\resumeops-rtx.token (restored from the backup), or asks
#     for it hidden: paste the token or the whole install command from https://one.dash.cloudflare.com > Networks >
#     Tunnels > resumeops-rtx > Configure. Only the token is kept, in C:\ProgramData\cloudflared\token, readable by
#     SYSTEM and Administrators only; never printed, never on a command line or in the service definition.
#  2. Installs or updates the Cloudflared service (delayed automatic start, restarted on failure) and a SYSTEM watchdog
#     task that starts it again if it is ever stopped (at boot and every 5 minutes).
#  3. Reports the tunnel connections registered at Cloudflare, the local dashboard and the public site.
# Install cloudflared first: winget install --id Cloudflare.cloudflared -e
$ErrorActionPreference = 'Stop'
$me = [Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()
if (-not $me.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    throw 'Open Windows PowerShell with "Run as administrator" and run this again.'
}
$exe = 'C:\Program Files (x86)\cloudflared\cloudflared.exe'
if (-not (Test-Path -LiteralPath $exe)) {
    $found = Get-Command cloudflared.exe -ErrorAction SilentlyContinue
    if (-not $found) { throw 'cloudflared is not installed: winget install --id Cloudflare.cloudflared -e' }
    $exe = $found.Source
}
$dir = 'C:\ProgramData\cloudflared'
$tokenFile = Join-Path $dir 'token'
$log = Join-Path $dir 'cloudflared.log'
# The signed-in account's profile, also when this runs elevated as the same account.
$userToken = Join-Path $env:USERPROFILE '.cloudflared\resumeops-rtx.token'

function Save-Token([string]$Token) {
    New-Item -ItemType Directory -Force -Path $dir | Out-Null
    & icacls.exe $dir /inheritance:r /grant:r 'SYSTEM:(OI)(CI)F' 'Administrators:(OI)(CI)F' | Out-Null
    [IO.File]::WriteAllText($tokenFile, $Token.Trim(), (New-Object Text.UTF8Encoding($false)))
}
function Get-TunnelId([string]$Token) {
    try {
        $b = $Token.Replace('-', '+').Replace('_', '/'); while ($b.Length % 4) { $b += '=' }
        return ([Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($b)) | ConvertFrom-Json).t
    } catch { return $null }
}

if (-not (Test-Path -LiteralPath $tokenFile) -and (Test-Path -LiteralPath $userToken)) {
    Save-Token ([IO.File]::ReadAllText($userToken))
    Write-Host 'RESULT reused the saved resumeops-rtx token'
}
if (-not (Test-Path -LiteralPath $tokenFile)) {
    Write-Host 'Get the token: https://one.dash.cloudflare.com > Networks > Tunnels > resumeops-rtx > Configure,' -ForegroundColor Cyan
    Write-Host 'choose Windows, and copy the install command shown. Paste it below.'
    for ($try = 1; $try -le 3 -and -not (Test-Path -LiteralPath $tokenFile); $try++) {
        $secure = Read-Host 'Paste the tunnel token or the whole command (hidden)' -AsSecureString
        $bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
        try { $raw = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($bstr) }
        finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr); $secure.Dispose() }
        $token = if ($raw -match '(eyJ[A-Za-z0-9_\-+/=]{40,})') { $Matches[1] } else { $null }
        $raw = $null
        if (-not $token -or -not (Get-TunnelId $token)) {
            Write-Host 'That does not look like a Cloudflare tunnel token. Try again.' -ForegroundColor Yellow
            continue
        }
        Save-Token $token
        Write-Host "RESULT token saved for tunnel id $(Get-TunnelId $token) (readable by SYSTEM and Administrators only)"
        $token = $null
    }
    if (-not (Test-Path -LiteralPath $tokenFile)) { throw 'No valid token entered; nothing installed.' }
}

$bin = "`"$exe`" tunnel --no-autoupdate --loglevel info --logfile `"$log`" run --token-file `"$tokenFile`""
$service = Get-Service -Name Cloudflared -ErrorAction SilentlyContinue
if ($service) {
    Stop-Service -Name Cloudflared -Force -ErrorAction SilentlyContinue
    Start-Sleep -Seconds 3
    Set-ItemProperty -Path 'HKLM:\SYSTEM\CurrentControlSet\Services\Cloudflared' -Name ImagePath -Value $bin
} else {
    New-Service -Name Cloudflared -DisplayName 'Cloudflared (resumeops-rtx)' -Description 'Cloudflare Tunnel connector for resumeops.tech' `
        -BinaryPathName $bin -StartupType Automatic | Out-Null
}
& sc.exe config Cloudflared start= delayed-auto | Out-Null
& sc.exe failure Cloudflared reset= 86400 actions= restart/5000/restart/10000/restart/30000 | Out-Null
& sc.exe failureflag Cloudflared 1 | Out-Null
if (Test-Path -LiteralPath $log) { Rename-Item -LiteralPath $log ('cloudflared-{0:yyyyMMdd-HHmmss}.log' -f (Get-Date)) -ErrorAction SilentlyContinue }
Start-Service -Name Cloudflared

$watchdog = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument (
    '-NoProfile -NonInteractive -Command "if ((Get-Service Cloudflared).Status -ne ''Running'') { Start-Service Cloudflared }"')
$triggers = @((New-ScheduledTaskTrigger -AtStartup),
              (New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(5) -RepetitionInterval (New-TimeSpan -Minutes 5)))
$triggers[0].Delay = 'PT3M'
Register-ScheduledTask -TaskName 'Cloudflared Watchdog (resumeops)' -Action $watchdog -Trigger $triggers `
    -Principal (New-ScheduledTaskPrincipal -UserId 'SYSTEM' -LogonType ServiceAccount -RunLevel Highest) `
    -Settings (New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable `
        -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 2)) -Force | Out-Null
Write-Host 'RESULT watchdog task "Cloudflared Watchdog (resumeops)" registered (at boot and every 5 minutes)'

Write-Host 'Waiting for the tunnel to register with Cloudflare...'
$connections = 0
for ($i = 0; $i -lt 30 -and $connections -lt 2; $i++) {
    Start-Sleep -Seconds 2
    if (Test-Path -LiteralPath $log) {
        $connections = @(Select-String -LiteralPath $log -Pattern 'Registered tunnel connection' -ErrorAction SilentlyContinue).Count
    }
}
$state = Get-Service Cloudflared
Write-Host ('RESULT service {0}, registered connections {1}' -f $state.Status, $connections) -ForegroundColor $(if ($connections -ge 1) { 'Green' } else { 'Red' })
try { $local = (Invoke-WebRequest 'http://127.0.0.1:8765/' -UseBasicParsing -TimeoutSec 10).StatusCode } catch { $local = 'DOWN' }
Write-Host "RESULT local dashboard http://127.0.0.1:8765 -> $local"
# curl.exe: Windows PowerShell 5.1 throws on an HTTPS 302 with -MaximumRedirection 0.
$site = & curl.exe -s -o NUL -w '%{http_code}' --max-time 15 https://resumeops.tech/
$apply = & curl.exe -s -o NUL -w '%{http_code}' --max-time 15 https://resumeops.tech/apply
Write-Host "RESULT https://resumeops.tech/ -> HTTP $site (302 = the Cloudflare Access sign-in, as expected); /apply -> HTTP $apply"
if ($connections -lt 1) { throw "The tunnel did not register. See $log." }
