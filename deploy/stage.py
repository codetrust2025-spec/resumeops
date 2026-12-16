r"""Stage one merged ResumeOps commit for the "ResumeOps Auto Deploy" task (AGENTS.md, step 4):

    python stage.py <full 40-character sha of main> <pull request number>

One release at a time: staging is refused while pending\ holds a release, including the one being deployed. The task
takes it within a minute (this also asks Task Scheduler to start it now) and logs every step to
logs\<short sha>-<time>.log, which ends with a RESULT line. history\ keeps the record of every finished release.
"""
import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
TASK = 'ResumeOps Auto Deploy'


def stage(sha, pr, folder=HERE):
    """Write pending\\<sha>.json; returns its path. Raises SystemExit with the reason when refused."""
    sha = str(sha).strip().lower()
    if not re.fullmatch(r'[0-9a-f]{40}', sha):
        raise SystemExit('Give the full 40-character SHA of the merged commit on main.')
    if not re.fullmatch(r'[1-9][0-9]{0,6}', str(pr).strip()):
        raise SystemExit('Give the pull request number.')
    pending = Path(folder) / 'pending'
    pending.mkdir(parents=True, exist_ok=True)
    busy = sorted(path.name for path in pending.glob('*.json'))
    if busy:
        raise SystemExit(f'A release is already pending ({busy[0]}). One release at a time: stage this one after '
                         'that log ends with its RESULT line.')
    target = pending / f'{sha}.json'
    fd, temporary = tempfile.mkstemp(dir=pending, suffix='.tmp')  # not *.json: the task never reads a partial file
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as stream:
            json.dump({'sha': sha, 'pr': int(pr), 'staged_at': datetime.now().isoformat(timespec='seconds')},
                      stream, indent=2)
        os.replace(temporary, target)
    finally:
        Path(temporary).unlink(missing_ok=True)
    others = sorted(path.name for path in pending.glob('*.json') if path != target)
    if others:  # another stage.py won the race
        target.unlink(missing_ok=True)
        raise SystemExit(f'A release is already pending ({others[0]}); nothing was staged.')
    return target


def start_task():
    """Ask Task Scheduler to run the deploy task now (it also runs every minute). True when it accepted."""
    if os.name != 'nt':
        return False
    try:
        result = subprocess.run(['schtasks.exe', '/Run', '/TN', TASK], capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return result.returncode == 0


def main(argv):
    if len(argv) != 2:
        raise SystemExit(__doc__)
    path = stage(*argv)
    started = start_task()
    print(f'Staged {path.stem[:7]} (pull request #{int(argv[1])}). '
          + ('The deploy task has started. ' if started else f'"{TASK}" picks it up within a minute. ')
          + f'Follow {HERE / "logs"}\\{path.stem[:7]}-<time>.log until its RESULT line.')


if __name__ == '__main__':
    main(sys.argv[1:])
