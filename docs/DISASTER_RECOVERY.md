# ResumeOps disaster recovery

The 3 Dec 2026 Windows reset lost every ResumeOps record that was not in Git. The old backup's key had never been saved
off the laptop. `dashboard-config.json` was rebuilt by hand without two settings, and resumeops.tech then opened the
wrong homepage for four days. This document says where each part of production is kept and how to bring it all back.
Read it before you need it.

## Where each part is kept

| What | Kept in | Brought back by |
| --- | --- | --- |
| Code, release pipeline, boot and backup scripts, this runbook | GitHub `codetrust2025-spec/resumeops`, `main` | `git clone` |
| Every production setting, without secrets | `deploy/dashboard-config.template.json` in Git | step 5 |
| Candidate data, databases, local settings and secrets | Encrypted backup on this laptop: `C:\Users\codet\ResumeOpsBackup\repo`, hourly (no off-site copy) | steps 3-4 |
| The backup key | Your password manager, and on the laptop `ResumeOpsBackup\restic-key.dpapi` (only that Windows account can unlock it) | you |
| Access policy, tunnel routes, DNS, Turnstile | The Cloudflare account (nothing to restore) | - |

### What the backup holds
- **The data root, `C:\Users\codet\AI_Resume_Builder_v2_Windows`:**
  - candidates' `inbox`, `output`, `approvals`, `inbox-private` and `output-private`;
  - settings files such as `.resumeops-turnstile.json` and `role-catalog.json`;
  - logs.

  It leaves out `.venv`, `.git`, `.claude\worktrees` and `__pycache__`.
- **The SQLite databases**, as consistent copies in `ResumeOpsBackup\staging\*.sqlite3.bak`. The live files are left out, because a copy taken mid-write could be corrupt.
- **`C:\Users\codet\ResumeOpsDashboard`:**
  - `dashboard-config.json` and `release-state.json`;
  - the `releases` folder and the supervisor in use;
  - the release pipeline's `deploy\history` and `deploy\logs`.

  It leaves out `.venv` and `deploy\work`.
- **`C:\Users\codet\.cloudflared`**: the `resumeops-rtx` tunnel token and the Cloudflare origin certificate. These are secrets, protected by the backup's encryption.
- **`C:\Users\codet\ResumeOpsRecovery`** (the Overleaf recovery evidence) and **`C:\Users\codet\RestoreTools`** (the December 2026 recovery scripts and notes, without `wrangler`).
- **The backup's own `config.json` and `logs`.**

Snapshots taken before this file was added hold the data root, the databases, `dashboard-config.json`,
`release-state.json` and `ResumeOpsRecovery` only.

Not in the backup, because each is reinstalled:
- Python environments: `requirements.txt`.
- The Ollama model: `ollama pull qwen2.5:7b`.
- MiKTeX, Poppler and cloudflared.
- The scheduled tasks: the install scripts below.
- The watcher's Overleaf session (`%LOCALAPPDATA%\ResumeBuilderChrome`). Windows ties its cookies to the old installation, so you sign in again.

### The backup
- The task **ResumeOps Data Backup** runs `ResumeOps-Backup.ps1` → `resumeops_backup.py` at sign-in and every hour while you are signed in.
- Retention: 48 hours of hourly snapshots, 30 daily, 12 weekly and 24 monthly. Once a day it prunes and checks 10% of the data.
- The repository stays on this laptop. The operator turned the OneDrive copy off on 19 Dec 2026: no off-site copy is required.
  - The copy made until then is still in `C:\Users\codet\OneDrive\ResumeOpsBackup`, no longer updated.
  - A failed disk, a lost laptop, or a reset that removes `C:\Users\codet` takes the backup with it (see *When something cannot be restored*).
  - To keep a copy elsewhere again, run the installer with `-Mirror <folder>`. Each run then mirrors the encrypted repository there with `robocopy /MIR`, and refuses when that folder holds a *different* repository.
- `ResumeOpsBackup\status.json` shows `last_success`, `snapshot` and `last_error`, and `logs\backup.log` keeps the history. The release pipeline also takes a backup and reads it back before every deploy.
- Install or update it from a normal PowerShell, in the repository:
  ```powershell
  powershell -NoProfile -ExecutionPolicy Bypass -File deploy\backup\Install-ResumeOpsBackup.ps1
  ```
  It keeps an existing repository and key, updates the scripts and the task, and runs one backup.

## Routine checks
- **Every month, a restore drill.** It restores the latest snapshot into a scratch folder, compares every file and database with the live ones, and deletes the copy. It changes nothing.
  ```powershell
  powershell -NoProfile -ExecutionPolicy Bypass -File $env:USERPROFILE\ResumeOpsBackup\Restore-ResumeOpsBackup.ps1 -Drill
  ```
  Expect `RESULT: the backup holds every live file that existed when it was taken` and exit code 0. Files "changed on the live side since the snapshot" are normal. Any "LIVE FILES THE BACKUP LACKS" line is not.
- **After you change your password manager**, run `Test-BackupKey.ps1` (in `ResumeOpsBackup`) from your own terminal. It checks the saved key against the repository on this laptop.

## Recover after a Windows reset or on a new laptop
Restore the data before anything starts processing. Run each command from the folder the step names.

0. **Windows and the backup.**
   - Sign in to Windows as `codet`. The paths and the dashboard installer expect that account.
   - Check that the backup repository is still at `C:\Users\codet\ResumeOpsBackup\repo`. It is the only copy. If it did not survive, see *When something cannot be restored*.
1. **Tools** (normal PowerShell; open a new one afterwards):
   ```powershell
   winget install --id Git.Git -e
   winget install --id Python.Python.3.12 -e
   winget install --id restic.restic -e
   winget install --id Ollama.Ollama -e
   winget install --id MiKTeX.MiKTeX -e
   winget install --id oschwartz10612.Poppler -e
   winget install --id Cloudflare.cloudflared -e
   winget install --id GitHub.cli -e
   ollama pull qwen2.5:7b
   ```
2. **Code**:
   ```powershell
   git clone https://github.com/codetrust2025-spec/resumeops.git C:\Users\codet\AI_Resume_Builder_v2_Windows
   Set-Location C:\Users\codet\AI_Resume_Builder_v2_Windows
   py -3.12 -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   .\.venv\Scripts\python.exe -m playwright install chromium
   ```
3. **Data.** Restore the latest snapshot from the backup repository into an empty folder, then copy back what is missing. It never overwrites a file, and it restores a database only where the live one is missing or empty.
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File deploy\backup\Restore-ResumeOpsBackup.ps1 -AskKey -Target C:\restore-resumeops -Apply
   ```
   It asks for the key from your password manager without showing it. It ends with a `RESULT` line and the number of files and databases copied back. This brings back:
   - the candidates' files;
   - the databases;
   - `C:\Users\codet\ResumeOpsDashboard`;
   - `.cloudflared`, `ResumeOpsRecovery` and `RestoreTools`.

   Keep `C:\restore-resumeops` until step 10 passes, then delete it: it holds candidate data.
4. **Backup** (normal PowerShell, in the repository):
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File deploy\backup\Install-ResumeOpsBackup.ps1
   ```
   It keeps the repository, asks for the key once if `restic-key.dpapi` is missing, registers the hourly task, and runs a backup into the **same** repository. If that backup fails because Windows can no longer unlock the old `restic-key.dpapi`, move that file aside and run the installer again; it then asks for the key.
5. **Dashboard folder.**
   - **If step 3 restored `ResumeOpsDashboard` with `releases\<active release>`,** only its Python environment is missing:
     ```powershell
     Set-Location C:\Users\codet\ResumeOpsDashboard
     py -3.12 -m venv .venv
     .\.venv\Scripts\python.exe -m pip install -r requirements.txt
     ```
   - **If it is missing** (a snapshot from before this runbook), build it from the commit that ran, or `origin/main`:
     ```powershell
     $sha = git -C C:\Users\codet\AI_Resume_Builder_v2_Windows rev-parse origin/main
     $name = 'live-' + $sha.Substring(0, 7)
     $home_ = 'C:\Users\codet\ResumeOpsDashboard'
     New-Item -ItemType Directory -Force "$home_\releases\$name", "$home_\logs" | Out-Null
     git -C C:\Users\codet\AI_Resume_Builder_v2_Windows archive --format=tar -o "$env:TEMP\dashboard.tar" $sha dashboard
     tar -xf "$env:TEMP\dashboard.tar" -C "$env:TEMP"; Copy-Item "$env:TEMP\dashboard\*" "$home_\releases\$name" -Recurse
     foreach ($file in 'dashboard_supervisor.py', 'Install-ResumeOpsBoot.ps1', 'requirements.txt') {
         cmd /c "git -C C:\Users\codet\AI_Resume_Builder_v2_Windows show ${sha}:$file > $home_\$file"
     }
     [IO.File]::WriteAllText("$home_\release-state.json", (@{ active = $name } | ConvertTo-Json))
     ```
     Then create its Python environment as above.
   - **If `dashboard-config.json` is missing,** copy `deploy\dashboard-config.template.json` to `C:\Users\codet\ResumeOpsDashboard\dashboard-config.json` and replace the three placeholders:
     - `team`: the `<team>` in `<team>.cloudflareaccess.com` (Cloudflare Zero Trust > Settings).
     - `audience`: the Application Audience (AUD) tag of the resumeops.tech application (Zero Trust > Access > Applications).
     - `operator_accounts`: the administrator's Cloudflare Access email.

     Never set `"automation_first": false`. The checks refuse it, because resumeops.tech must open the automated dashboard.
   - Put the project root at the release's commit; production runs detached:
     ```powershell
     git -C C:\Users\codet\AI_Resume_Builder_v2_Windows checkout --detach <full sha of the active release>
     ```
6. **Dashboard at boot** (elevated PowerShell):
   ```powershell
   Set-Location C:\Users\codet\ResumeOpsDashboard
   powershell -NoProfile -ExecutionPolicy Bypass -File .\Install-ResumeOpsBoot.ps1 -Start
   ```
   It first verifies the configuration and the release on port 18765, then registers and starts the boot task. It ends when `dashboard_supervisor.py check` passes.
7. **Overleaf session and watcher.** In a normal PowerShell, in the repository, sign in to Overleaf as the account owner in the browser that opens:
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File .\setup_windows.ps1 -ConnectOverleaf
   ```
   Then, in an elevated PowerShell (Windows asks for your password in its own dialog):
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File .\Install-ResumeOpsWatcherBoot.ps1
   ```
8. **Tunnel** (elevated PowerShell, in the repository). It reuses the restored token, or asks for it hidden:
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File deploy\Install-ResumeOpsTunnel.ps1
   ```
9. **Release pipeline** (normal PowerShell, in the repository):
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File deploy\Install-ResumeOpsAutoDeploy.ps1
   ```
10. **Verify. Don't stop because the site loads.**
    - The configuration, homepage and health:
      ```powershell
      & C:\Users\codet\ResumeOpsDashboard\.venv\Scripts\python.exe C:\Users\codet\ResumeOpsDashboard\dashboard_supervisor.py check
      ```
      Expect `Home (the automated dashboard), JavaScript, CSS, status, the origin JWT gate and the configuration passed.`
    - The restore drill (Routine checks) exits 0.
    - `curl.exe -s -o NUL -w '%{http_code}' https://resumeops.tech/` prints `302` (the Access sign-in), and `/apply` prints `200`.
    - Signed in to https://resumeops.tech as the administrator:
      - `/` is the automated dashboard: **My Resumes**, with the **Candidates** tab;
      - Candidates lists the applications;
      - the shared History lists the restored versions.
    - Generate one resume end to end for a fictional candidate (`examples\`), never a real one.
    - Restart Windows once. Without signing in, check that `https://resumeops.tech/apply` answers. Sign in, then run `check` again.

## When something cannot be restored
- **The laptop's disk is lost or wiped.** The backup was on it, so candidate data and local settings cannot be restored from it.
  - If you kept the OneDrive copy made until 19 Dec 2026 (`OneDrive\ResumeOpsBackup`), it holds the data up to then. Restore from it in step 3 with `-Repository <that folder>`.
  - Otherwise rebuild from Git and the template (steps 1-2 and 5-10).
- **The backup key is lost.** No snapshot can be read; this happened on 3 Dec 2026. Move `ResumeOpsBackup\repo` aside, keeping it in case the key turns up. `Install-ResumeOpsBackup.ps1` then creates a new repository and tells you how to save its new key.
- **The tunnel token is lost.** Find it in Cloudflare Zero Trust > Networks > Tunnels > resumeops-rtx > Configure. `Install-ResumeOpsTunnel.ps1` asks for it.
- **`dashboard-config.json` is lost.** Rebuild it from the template (step 5).
