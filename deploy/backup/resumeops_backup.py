"""ResumeOps data backup. Run hourly by the "ResumeOps Data Backup" task through ResumeOps-Backup.ps1, which supplies
RESTIC_PASSWORD from the DPAPI-protected key file. Never prints the key or candidate content.

Installed to C:\\Users\\codet\\ResumeOpsBackup by deploy\\backup\\Install-ResumeOpsBackup.ps1; docs/DISASTER_RECOVERY.md
explains the backup and how to restore it.

 1. Copies every non-empty SQLite database consistently (SQLite backup API) into staging\\.
 2. Takes an encrypted restic snapshot (repo\\) of everything production needs that is not in Git: the data root
    (candidates' inbox, output, approvals, private work, settings files), the SQLite copies in staging\\, the dashboard
    folder (dashboard-config.json, release-state.json, the releases and supervisor in use, the release pipeline's
    history and logs), the Overleaf recovery evidence, the Cloudflare tunnel's credentials, the December 2026
    recovery scripts, and this backup's own settings and log.
 3. Keeps 48 h of hourly snapshots, 30 daily, 12 weekly, 24 monthly; prunes and checks the repository once a day.
 4. Only if config.json names a "mirror" folder (none since 19 Dec 2026: the repository stays on this laptop), mirrors
    the encrypted repository there, and only when that folder is empty or already holds this same repository: a new
    repository (after a Windows reset) never replaces the copy.
 5. Writes status.json (last success, snapshot id) for monitoring and the release pipeline.
"""
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent
HOME = Path(os.environ.get('USERPROFILE') or Path.home())
RESTIC = str(BASE / 'bin' / 'restic.exe')
REPO = BASE / 'repo'
DATA_ROOT = HOME / 'AI_Resume_Builder_v2_Windows'
DASHBOARD = HOME / 'ResumeOpsDashboard'
EXTRA = [
    DASHBOARD,                        # dashboard-config.json, release-state.json, releases\, deploy\history and logs
    HOME / 'ResumeOpsRecovery',       # the Overleaf recovery evidence
    HOME / '.cloudflared',            # the resumeops-rtx tunnel's token and origin certificate (secrets: encrypted)
    HOME / 'RestoreTools',            # the December 2026 recovery scripts and their status notes
    BASE / 'config.json',
    BASE / 'logs',
]
EXCLUDES = [
    str(DATA_ROOT / '.venv'), str(DATA_ROOT / '.git'),
    # Claude Code session worktrees: copies of the repository's code (on GitHub), not candidate data.
    str(DATA_ROOT / '.claude' / 'worktrees'),
    str(DASHBOARD / '.venv'),             # rebuilt from requirements.txt
    str(DASHBOARD / 'deploy' / 'work'),   # the release pipeline's scratch exports
    '__pycache__', '*.sqlite3', '*.sqlite3-journal', '*.sqlite3-wal', '*.sqlite3-shm',
    str(HOME / 'ResumeOpsRecovery' / '*' / 'staging-*'),
    str(HOME / '.cloudflared' / '*.log'),
    str(HOME / 'RestoreTools' / 'wrangler'),  # a downloaded command-line tool (160 MB)
]
STATUS = BASE / 'status.json'
LOG = BASE / 'logs' / 'backup.log'
DAY = 86400


def log(message):
    LOG.parent.mkdir(exist_ok=True)
    with open(LOG, 'a', encoding='utf-8') as f:
        f.write(time.strftime('%Y-%m-%dT%H:%M:%S ') + message + '\n')


def restic(*args):
    run = subprocess.run([RESTIC, '-r', str(REPO), '--no-cache', *args], capture_output=True, text=True,
                         encoding='utf-8', errors='replace', timeout=3600)
    if run.returncode != 0:
        raise RuntimeError(f"restic {args[0]} exit {run.returncode}: {(run.stderr or '')[-500:]}")
    return run.stdout


def stage_databases(data_root, staging):
    """Consistent copies of every non-empty SQLite database in the data root, as <relative path>.sqlite3.bak. The live
    *.sqlite3 files are excluded from the snapshot: a copy taken mid-write could be corrupt."""
    shutil.rmtree(staging, ignore_errors=True)
    staging.mkdir()
    copied = 0
    for db in Path(data_root).rglob('*.sqlite3'):
        relative = db.relative_to(data_root)
        if relative.parts[0] in ('.venv', '.git') or relative.parts[:2] == ('.claude', 'worktrees'):
            continue
        if db.stat().st_size == 0:
            continue
        target = staging / (str(relative) + '.bak')
        target.parent.mkdir(parents=True, exist_ok=True)
        source = sqlite3.connect(f'file:{db}?mode=ro', uri=True, timeout=30)
        dest = sqlite3.connect(target)
        try:
            with dest:
                source.backup(dest)
        finally:
            source.close()
            dest.close()
        copied += 1
    return copied


def backup_paths(staging):
    return [str(DATA_ROOT), str(staging)] + [str(path) for path in EXTRA if path.exists()]


def check_mirror(repo, mirror):
    """robocopy /MIR makes the mirror an exact copy of the local repository and deletes everything else there. After a
    Windows reset, a newly created local repository would wipe the off-site copy, the only one left. restic writes a
    repository's 'config' file once, when the repository is created, so equal bytes mean the same repository."""
    local, remote = Path(repo) / 'config', Path(mirror) / 'config'
    if not local.is_file():
        raise RuntimeError(f'{repo} is not a backup repository')
    if remote.exists() and remote.read_bytes() != local.read_bytes():
        raise RuntimeError(f'{mirror} holds a different backup repository, so it was not replaced. Restore from it '
                           'first (docs/DISASTER_RECOVERY.md), or move it aside if it is no longer needed')
    if not remote.exists() and Path(mirror).is_dir() and any(Path(mirror).iterdir()):
        raise RuntimeError(f'{mirror} holds other files, so it was not replaced')


def mirror_repository(repo, mirror):
    check_mirror(repo, mirror)
    run = subprocess.run(['robocopy', str(repo), str(mirror), '/MIR', '/R:2', '/W:5', '/NP', '/NFL', '/NDL'],
                         capture_output=True, text=True)
    if run.returncode >= 8:
        raise RuntimeError(f'mirror to {mirror} failed (robocopy {run.returncode})')


def main():
    if not os.environ.get('RESTIC_PASSWORD'):
        raise RuntimeError('no repository key in this process')
    status = json.loads(STATUS.read_text(encoding='utf-8-sig')) if STATUS.exists() else {}
    config = json.loads((BASE / 'config.json').read_text(encoding='utf-8-sig')) if (BASE / 'config.json').exists() else {}
    staging = BASE / 'staging'
    copied = stage_databases(DATA_ROOT, staging)
    args = ['backup', '--json', '--tag', 'resumeops-data', '--host', 'RTX4060']
    for pattern in EXCLUDES:
        args += ['--exclude', pattern]
    out = restic(*args, *backup_paths(staging))
    summary = next((json.loads(line) for line in reversed(out.splitlines())
                    if line.startswith('{') and '"summary"' in line), {})
    snapshot = summary.get('snapshot_id', '')[:8]
    log(f"backup ok snapshot={snapshot} sqlite={copied} files_new={summary.get('files_new')} "
        f"files_changed={summary.get('files_changed')} total_files={summary.get('total_files_processed')} "
        f"bytes={summary.get('total_bytes_processed')}")
    now = time.time()
    if now - status.get('last_maintenance', 0) > DAY:
        restic('forget', '--tag', 'resumeops-data', '--keep-within', '48h', '--keep-daily', '30',
               '--keep-weekly', '12', '--keep-monthly', '24', '--prune')
        restic('check', '--read-data-subset', '10%')
        status['last_maintenance'] = now
        log('maintenance ok (forget/prune, check 10% of data)')
    mirror = config.get('mirror')
    if mirror:
        mirror_repository(REPO, mirror)
        status['last_mirror'] = now
        log(f'mirror ok -> {mirror}')
    status.update(last_success=now, last_success_text=time.strftime('%Y-%m-%d %H:%M:%S'), snapshot=snapshot,
                  last_error=None)
    STATUS.write_text(json.dumps(status, indent=2), encoding='utf-8')


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        log(f'ERROR {type(exc).__name__}: {str(exc)[:600]}')
        try:
            status = json.loads(STATUS.read_text(encoding='utf-8')) if STATUS.exists() else {}
            status.update(last_error=f'{time.strftime("%Y-%m-%d %H:%M:%S")} {type(exc).__name__}: {str(exc)[:300]}')
            STATUS.write_text(json.dumps(status, indent=2), encoding='utf-8')
        except OSError:
            pass
        sys.exit(1)
