"""Compare a restored ResumeOps backup with the live files, and on request copy back only what the live side lacks.

    python restore_check.py <restored home> <snapshot.json> [--home C:\\Users\\codet] [--apply] [--json report.json]

<restored home> is the folder that Restore-ResumeOpsBackup.ps1 restored the snapshot's C:\\Users\\<account> subtree into.
<snapshot.json> is the snapshot's entry from `restic snapshots --json`: its time and the paths it covers.

For every file the snapshot holds, the report says whether the live file is identical, changed since the snapshot,
or missing (restorable). For every live file under the snapshot's paths that existed before the snapshot started, it
checks that the snapshot holds it: one that is absent is data this backup would lose, and the exit code is 1. SQLite
databases are compared by their row counts per table (the snapshot holds consistent copies, staging\\*.sqlite3.bak).

--apply copies back only restored files that the live side lacks, and a database copy only where the live database is
missing or empty. It never overwrites a live file. Stop the dashboard and the watcher first.

Prints counts and file paths only, never file contents.
"""
import argparse
import fnmatch
import hashlib
import json
import os
import re
import shutil
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from resumeops_backup import EXCLUDES  # noqa: E402  (what the backup leaves out on purpose)

DATA_ROOT_NAME = 'AI_Resume_Builder_v2_Windows'
STAGING = Path('ResumeOpsBackup') / 'staging'
LIST_LIMIT = 50  # paths listed per category in the report; the counts are always complete


def snapshot_time(text):
    """restic writes nanoseconds (2026-12-08T12:35:01.123456789+05:30); Python reads at most microseconds."""
    text = re.sub(r'(\.\d{6})\d+', r'\1', text.replace('Z', '+00:00'))
    return datetime.fromisoformat(text).timestamp()


def extended(path):
    """The path in Windows' extended-length form (\\\\?\\C:\\...), which file calls accept past 260 characters even while
    long paths are off (LongPathsEnabled = 0, as on the production laptop). The drill restores into
    %TEMP%\\resumeops-restore-<time>, where a candidate's approvals\\private-<hash>-<hash>\\<file>.json reached 282
    characters: os.walk skipped those folders without a word, and a complete backup was reported as lacking three
    files (19 Dec 2026). Every file call here goes through this form; matching and the report use plain()."""
    if os.name != 'nt':
        return Path(path)
    text = str(path)
    if text.startswith('\\\\?\\'):
        return Path(text)
    text = os.path.abspath(text)  # the extended form is taken literally: no '..', '/' or relative parts
    return Path('\\\\?\\UNC\\' + text[2:] if text.startswith('\\\\') else '\\\\?\\' + text)


def plain(path):
    """extended() undone: the path as restic, the exclude patterns and people write it."""
    text = str(path)
    if text.startswith('\\\\?\\UNC\\'):
        return Path('\\\\' + text[len('\\\\?\\UNC\\'):])
    return Path(text[len('\\\\?\\'):] if text.startswith('\\\\?\\') else text)


def excluded(path, patterns=None):
    """restic's --exclude, as resumeops_backup.py uses it: an absolute pattern matches a path or any folder above it;
    a bare pattern matches any one path component."""
    path = plain(path)
    text = os.path.normcase(str(path))
    for pattern in EXCLUDES if patterns is None else patterns:
        if os.path.isabs(pattern) or re.match(r'^[A-Za-z]:', pattern):
            pattern = os.path.normcase(pattern)
            if fnmatch.fnmatchcase(text, pattern) or any(
                    fnmatch.fnmatchcase(os.path.normcase(str(parent)), pattern) for parent in Path(path).parents):
                return True
        elif any(fnmatch.fnmatchcase(os.path.normcase(part), os.path.normcase(pattern)) for part in Path(path).parts):
            return True
    return False


def digest(path):
    hasher = hashlib.sha256()
    with open(path, 'rb') as stream:
        for block in iter(lambda: stream.read(1 << 20), b''):
            hasher.update(block)
    return hasher.hexdigest()


def modified(path):
    """When the file last changed. restic restores modification times, and the backup reads the files whose
    modification time is before it starts."""
    return path.stat().st_mtime


def row_counts(database):
    # The plain form: in a URI, the '?' of \\?\ would start the query. The database copies sit near the top of the
    # restored tree (ResumeOpsBackup\staging), far from 260 characters.
    connection = sqlite3.connect(f'file:{plain(database)}?mode=ro', uri=True, timeout=30)
    try:
        tables = [row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")]
        return {table: connection.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0] for table in tables}
    finally:
        connection.close()


def files_under(root):
    if root.is_file():
        yield root
        return
    for folder, folders, names in os.walk(root):
        folders[:] = [name for name in folders if not excluded(Path(folder) / name)]
        for name in names:
            path = Path(folder) / name
            if not excluded(path) and path.is_file():
                yield path


def compare(restored, home, snapshot):
    restored, home = extended(restored), extended(home)
    started = snapshot_time(snapshot['time'])
    covered = [Path(path) for path in snapshot['paths']]
    report = {'snapshot': snapshot.get('short_id') or snapshot.get('id', '')[:8], 'snapshot_time': snapshot['time'],
              'identical': [], 'changed_since': [], 'differs': [], 'missing_live': [], 'not_in_backup': [],
              'databases': {}, 'database_missing_in_backup': []}
    held = set()
    for path in files_under(restored):
        relative = path.relative_to(restored)
        if relative.parts[:len(STAGING.parts)] == STAGING.parts:
            continue  # database copies: compared below
        held.add(os.path.normcase(str(relative)))
        live = home / relative
        if not live.is_file():
            report['missing_live'].append(str(relative))
        elif live.stat().st_size == path.stat().st_size and digest(live) == digest(path):
            report['identical'].append(str(relative))
        elif modified(live) >= started:
            report['changed_since'].append(str(relative))
        else:
            report['differs'].append(str(relative))
    for root in covered:
        try:
            relative_root = root.relative_to(plain(home))
        except ValueError:
            continue
        if relative_root.parts[:len(STAGING.parts)] == STAGING.parts:
            continue
        live_root = home / relative_root
        if not live_root.exists():
            continue
        for live in files_under(live_root):
            relative = live.relative_to(home)
            if os.path.normcase(str(relative)) in held:
                continue
            if live.name.endswith('.sqlite3') or modified(live) >= started:
                continue  # databases are compared below; this file is newer than the snapshot
            report['not_in_backup'].append(str(relative))
    # Databases: the snapshot's consistent copies against the live databases. A live one that is missing or empty
    # (recreated after a reset) is null, and --apply restores it.
    data_root = home / DATA_ROOT_NAME
    staging = restored / STAGING
    if staging.is_dir():
        for copy in sorted(staging.rglob('*.sqlite3.bak')):
            relative = str(copy.relative_to(staging))[:-len('.bak')]
            live = data_root / relative
            report['databases'][relative] = {
                'backup': row_counts(copy),
                'live': row_counts(live) if live.is_file() and live.stat().st_size else None}
    if any(os.path.normcase(str(root)) == os.path.normcase(str(plain(data_root))) for root in covered):
        for live in files_under_databases(data_root):
            relative = str(live.relative_to(data_root))
            if relative not in report['databases'] and modified(live) < started:
                report['database_missing_in_backup'].append(relative)
    return report


def files_under_databases(data_root):
    for folder, folders, names in os.walk(data_root):
        folders[:] = [name for name in folders if not excluded(Path(folder) / name, [
            pattern for pattern in EXCLUDES if '.sqlite3' not in pattern])]
        for name in names:
            path = Path(folder) / name
            if name.endswith('.sqlite3') and path.is_file() and path.stat().st_size:
                yield path


def apply(report, restored, home):
    """Copy back what the live side lacks; never overwrite. Returns the counts."""
    restored, home = extended(restored), extended(home)
    files = databases = 0
    for relative in report['missing_live']:
        target = home / relative
        if target.exists():
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(restored / relative, target)
        files += 1
    for relative, counts in report['databases'].items():
        target = home / DATA_ROOT_NAME / relative
        if counts['live'] is not None or (target.exists() and target.stat().st_size):
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(restored / STAGING / (relative + '.bak'), target)
        databases += 1
    return {'files': files, 'databases': databases}


def summary(report):
    lines = [f"Snapshot {report['snapshot']} taken {report['snapshot_time']}"]
    for key, label in (('identical', 'identical to the live file'),
                       ('changed_since', 'changed on the live side since the snapshot'),
                       ('differs', 'different although the live file is older than the snapshot'),
                       ('missing_live', 'in the backup but not on the live side (restorable)'),
                       ('not_in_backup', 'LIVE FILES THE BACKUP LACKS')):
        lines.append(f'  {len(report[key]):6d} {label}')
        if key in ('differs', 'missing_live', 'not_in_backup'):
            lines.extend(f'           {path}' for path in report[key][:LIST_LIMIT])
    for name, counts in report['databases'].items():
        lines.append(f'  database {name}: backup {counts["backup"]}, live {counts["live"]}')
    for name in report['database_missing_in_backup']:
        lines.append(f'  DATABASE THE BACKUP LACKS: {name}')
    return '\n'.join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('restored')
    parser.add_argument('snapshot')
    parser.add_argument('--home', default=os.environ.get('USERPROFILE') or str(Path.home()))
    parser.add_argument('--apply', action='store_true')
    parser.add_argument('--json')
    args = parser.parse_args()
    snapshot = json.loads(Path(args.snapshot).read_text(encoding='utf-8-sig'))
    report = compare(args.restored, args.home, snapshot)
    print(summary(report))
    if args.json:
        Path(args.json).write_text(json.dumps(report, indent=1), encoding='utf-8')
    if args.apply:
        copied = apply(report, args.restored, args.home)
        print(f"Copied back {copied['files']} files and {copied['databases']} databases; nothing was overwritten.")
    lost = report['not_in_backup'] or report['database_missing_in_backup']
    print('RESULT: ' + ('the backup lacks live data (listed above)' if lost else
                        'the backup holds every live file that existed when it was taken'))
    return 1 if lost else 0


if __name__ == '__main__':
    sys.exit(main())
