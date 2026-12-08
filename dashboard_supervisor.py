"""Supervise the loopback dashboard, validate releases, and promote only healthy upgrades."""
import argparse
import hashlib
import http.client
import json
import logging
import os
import re
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

HOME = Path(__file__).resolve().parent
CONTROL = HOME / 'release-state.json'
CONFIG = HOME / 'dashboard-config.json'
REQUIRED = ('resume_dashboard.py', 'cloudflare_access.py', 'check_cloudflare_access.py')
# Since December 2026 a release serves one dashboard at / (Create Resume, My Resumes, History, the Candidates tab).
DASHBOARD = ('automation.html', 'automation.js', 'automation.css', 'automation_jobs.py', 'builder.css', 'auth.js',
             'auth-renewed.js', 'recovery.js', 'durable_imports.py')
# Older releases (kept for a rollback) also served the classic builder, the AI builder and Operations.
CLASSIC = ('index.html', 'dashboard.js', 'dashboard.css', 'check_dashboard.py')
# The classic pages' addresses: the dashboard redirects each one to /.
LEGACY_PAGES = ('/automated', '/workflow', '/ai-builder', '/operations')
PORT = 8765
# A single slow probe must not kill in-flight uploads and downloads; restart after this many.
HEALTH_FAILURES = 3
# An active release that fails to start is retried this many times before any rollback: these failures have been
# transient on this host (live-c143842 failed eight starts in a row on 27-28 Nov 2026, then ran normally).
START_FAILURES = 3
# After the supervisor stops its own dashboard: how long stop() waits for the dashboard's whole process tree to exit,
# and how long the next start then waits for the port to be released before it refuses the port as occupied.
TREE_EXIT_SECONDS = 15
PORT_RELEASE_SECONDS = 20
LOGS = HOME / 'logs'

# The configuration the running supervisor loaded (it reads dashboard-config.json only when it starts).
LOADED = HOME / 'supervisor-state.json'
# Keys production needs; deploy/dashboard-config.template.json shows each one. Without operator_accounts nobody sees
# Candidates or the shared History (resumeops.tech, 4-7 Dec 2026).
REQUIRED_CONFIG = ('project_root', 'tool_paths', 'model', 'web_url', 'team', 'audience', 'operator_accounts')


class PortOccupied(RuntimeError):
    """Something answers on the dashboard's port. No release can start until it lets go, so this says nothing about
    the release that was being started."""

def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))

def automation_first(config):
    """Releases from before December 2026 serve the automated dashboard at / only with RESUMEOPS_AUTOMATION_FIRST=1
    (otherwise the classic nine-step builder), so a rollback to one still needs this. It is on unless the configuration
    says "automation_first": false: the dashboard-config.json rebuilt after the 3 Dec 2026 reset lacked the key, and
    resumeops.tech opened the classic builder from 4 to 8 Dec. Newer releases have only the dashboard."""
    return config.get('automation_first', True) is not False

def config_problems(config):
    """What is missing or wrong in dashboard-config.json, one sentence each (empty when nothing is)."""
    problems = [f'"{key}" is missing' for key in REQUIRED_CONFIG if key not in config]
    operators = config.get('operator_accounts')
    if 'operator_accounts' in config and (not isinstance(operators, list) or not operators or any(
            not isinstance(email, str) or not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+', email.strip())
            for email in operators)):
        problems.append('"operator_accounts" must list the administrator\'s email: without it nobody sees Candidates '
                        'or History')
    if 'automation_first' in config and not isinstance(config['automation_first'], bool):
        problems.append('"automation_first" must be true or false')
    if 'ai_first' in config:
        problems.append('"ai_first" is obsolete: the AI builder is part of the dashboard since December 2026, so '
                        'remove the setting')
    if config.get('automation_first') is False:
        problems.append('"automation_first" is false: a rollback to a release from before December 2026 would open the '
                        'classic builder instead of the dashboard')
    if 'web_url' in config and not re.fullmatch(r'https://[a-z0-9.-]+', str(config['web_url'])):
        problems.append('"web_url" must be the site\'s https origin, with no path')
    if 'tool_paths' in config and not isinstance(config['tool_paths'], list):
        problems.append('"tool_paths" must be a list of folders')
    if 'team' in config and not re.fullmatch(r'[a-z0-9-]+', str(config['team'])):
        problems.append('"team" must be the Cloudflare Zero Trust team name')
    if 'audience' in config and not re.fullmatch(r'[0-9a-f]{64}', str(config['audience'])):
        problems.append('"audience" must be the Cloudflare Access application\'s AUD tag')
    return problems

def config_fingerprint():
    return hashlib.sha256(CONFIG.read_bytes()).hexdigest()

def loaded_problems():
    """Whether the running supervisor uses dashboard-config.json as it is now. It reads the file only when it starts,
    so an edit takes effect only after an administrator restarts it (the 7 Dec 2026 operator change waited 14 hours)."""
    try:
        loaded = read(LOADED)
    except (OSError, ValueError):
        return ['The running supervisor has not reported the configuration it loaded: an administrator restarts it '
                'with Install-ResumeOpsBoot.ps1 -Start']
    if loaded.get('config_sha256') != config_fingerprint():
        return [f'dashboard-config.json changed after the supervisor started ({loaded.get("started_text")}): an '
                'administrator restarts it with Install-ResumeOpsBoot.ps1 -Start']
    return []

def write(path, value):
    fd, temporary = tempfile.mkstemp(dir=HOME, suffix='.json')
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as stream:
            json.dump(value, stream, indent=2)
        os.replace(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)

def release(name):
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,79}', name):
        raise ValueError('Invalid release name')
    folder = HOME / 'releases' / name
    files = REQUIRED
    if (folder / 'index.html').is_file():
        # An older release, kept for a rollback: the classic builder and whatever else it shipped.
        files += CLASSIC
        if '/builder.js' in (folder / 'index.html').read_text(encoding='utf-8'):
            files += ('builder.js', 'builder.css', 'operations.html')
        if (folder / 'ai-builder.html').is_file():
            files += ('ai-builder.html', 'ai-builder.js', 'ai-builder.css', 'recovery.js',
                      'auth.js', 'auth-renewed.js', 'durable_imports.py')
        if (folder / 'automation.html').is_file():
            files += ('automation.js', 'automation.css', 'automation_jobs.py')
    else:
        files += DASHBOARD
    missing = [file for file in files
               if not (folder / file).is_file() or not (folder / file).stat().st_size]
    if missing:
        raise RuntimeError(f'{name} is missing required files: {", ".join(missing)}')
    return folder

def fetch(port, path, host=None):
    url = f'http://127.0.0.1:{port}{path}'
    with urlopen(Request(url, headers={'Host': host} if host else {}), timeout=5) as response:
        assert response.status == 200, f'{path}: HTTP {response.status}'
        return response.headers.get_content_type(), response.read()

def probe(port, path):
    """The status and Location header of one request, without following a redirect."""
    connection = http.client.HTTPConnection('127.0.0.1', port, timeout=5)
    try:
        connection.request('GET', path)
        response = connection.getresponse()
        response.read()
        return response.status, response.getheader('Location')
    finally:
        connection.close()

def health(port, config):
    mime, homepage = fetch(port, '/')
    if probe(port, '/workflow')[0] == 302:
        dashboard_health(port, mime, homepage)
    else:
        classic_health(port, config, mime, homepage)  # an older release, kept for a rollback
    origin_health(port, config)

def dashboard_health(port, mime, homepage):
    """The dashboard: one page at / with its files, and every classic address leading to it."""
    if mime != 'text/html' or b'/automation.js' not in homepage or b'id="auto-jobs"' not in homepage:
        raise RuntimeError('/: the dashboard is not the homepage')
    for route, content_type, marker in (
            ('/automation.js', 'text/javascript', b'function'),
            ('/automation.css', 'text/css', b'.auto-page'),
            ('/builder.css', 'text/css', b'{'),
            ('/auth.js', 'text/javascript', b'ResumeAuth'),
            ('/recovery.js', 'text/javascript', b'indexedDB'),
            ('/auth-renewed.js', 'text/javascript', b'BroadcastChannel')):
        actual_type, body = fetch(port, route)
        if actual_type != content_type or marker not in body:
            raise RuntimeError(f'{route}: missing expected application content')
    for route in LEGACY_PAGES:
        status, location = probe(port, route)
        if status != 302 or location != '/':
            raise RuntimeError(f'{route}: does not lead to the dashboard (HTTP {status})')

def classic_health(port, config, mime, homepage):
    if automation_first(config) and b'/automation.js' not in homepage:
        # A release that has the automated dashboard must open it at /. (One without it keeps its own homepage, so
        # older releases still start for a rollback.)
        try:
            automated = fetch(port, '/automated')[1]
        except HTTPError as error:
            if error.code != 404:
                raise
            automated = b''
        if b'/automation.js' in automated:
            raise RuntimeError('/: the classic builder is the homepage instead of the automated dashboard')
    ai_homepage = b'id="ai-form"' in homepage
    if b'/automation.js' in homepage:
        for route, content_type in (('/automation.js', 'text/javascript'), ('/automation.css', 'text/css')):
            actual, body = fetch(port, route)
            if actual != content_type or not body:
                raise RuntimeError(f'{route}: missing automation asset')
    if mime != 'text/html' or (not ai_homepage and b'id="candidate"' not in homepage):
        raise RuntimeError('/: missing expected builder')
    assets = [
        ('/dashboard.js', 'text/javascript', b'function'),
        ('/dashboard.css', 'text/css', b'{'),
    ]
    ai_builder = ai_homepage
    if not ai_homepage:
        # Phase 1: the classic builder stays at /, and a release that ships the AI builder
        # must also serve it completely at /ai-builder. Older releases return 404 there.
        try:
            mime, page = fetch(port, '/ai-builder')
        except HTTPError as error:
            if error.code != 404:
                raise
            page = None
        if page is not None:
            if mime != 'text/html' or b'id="ai-form"' not in page:
                raise RuntimeError('/ai-builder: missing expected builder')
            ai_builder = True
    if ai_builder:
        assets.extend([
            ('/ai-builder.js', 'text/javascript', b'function'),
            ('/ai-builder.css', 'text/css', b'.ai-layout'),
            ('/recovery.js', 'text/javascript', b'indexedDB'),
            ('/auth-renewed.js', 'text/javascript', b'BroadcastChannel'),
            ('/workflow', 'text/html', b'id="candidate"'),
        ])
    if ai_builder or b'/builder.js' in homepage:
        assets.extend([
            ('/builder.js', 'text/javascript', b'function'),
            ('/builder.css', 'text/css', b'.masthead'),
            ('/operations', 'text/html', b'id="submit"'),
        ])
    for route, content_type, marker in assets:
        actual_type, body = fetch(port, route)
        if actual_type != content_type or marker not in body:
            raise RuntimeError(f'{route}: missing expected application content')

def origin_health(port, config):
    """Every release: the status API, and the public host refused without a Cloudflare Access token."""
    mime, body = fetch(port, '/api/status')
    status = json.loads(body)
    if (mime != 'application/json' or not isinstance(status.get('healthy'), bool)
            or not isinstance(status.get('jobs'), list) or not isinstance(status.get('revisions'), list)):
        raise RuntimeError('/api/status: unexpected dashboard schema')
    try:
        fetch(port, '/', config['web_url'].removeprefix('https://'))
    except HTTPError as error:
        if error.code == 403:
            return
        raise
    raise RuntimeError('Public Host without JWT was accepted')

def spawn(name, port, config, output):
    folder = release(name)
    project = Path(config['project_root'])
    if not (project / 'resume_bot' / 'profile.py').is_file():
        raise RuntimeError('Configured project root is unavailable')
    env = os.environ.copy()
    if config.get('code_root'):
        env['RESUMEOPS_CODE_ROOT'] = config['code_root']
    env['PATH'] = os.pathsep.join([*config['tool_paths'], env['PATH']])
    # Environment variables, not flags: releases that predate them ignore them, so rollback still works. Older
    # releases read RESUMEOPS_AUTOMATION_FIRST; RESUMEOPS_AI_FIRST (the removed AI builder at /) is never passed on.
    env.pop('RESUMEOPS_AI_FIRST', None)
    env.pop('RESUMEOPS_AUTOMATION_FIRST', None)
    if automation_first(config):
        env['RESUMEOPS_AUTOMATION_FIRST'] = '1'
    operators = config.get('operator_accounts', [])
    if not isinstance(operators, list) or any(not isinstance(email, str) or '@' not in email for email in operators):
        raise RuntimeError('operator_accounts must be a list of authorized email identities')
    if operators:
        env['RESUMEOPS_OPERATOR_ACCOUNTS'] = ','.join(operators)
    return subprocess.Popen([
        sys.executable, '-u', str(folder / 'resume_dashboard.py'), '--root', str(project),
        '--port', str(port), '--model', config['model'], '--web-url', config['web_url'],
        '--access-team', config['team'], '--access-audience', config['audience'],
    ], cwd=folder, stdout=output, stderr=subprocess.STDOUT, env=env)

class ProcessTree:
    """Process ``pid`` and every process below it, from one snapshot of the Windows process table. Each member is
    opened before anything is killed, which pins it: waiting on it later cannot mistake a new process that reuses
    its id for it."""
    SYNCHRONIZE = 0x00100000
    PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
    TH32CS_SNAPPROCESS = 0x2

    def __init__(self, pid):
        import ctypes
        from ctypes import wintypes

        class Entry(ctypes.Structure):  # PROCESSENTRY32W
            _fields_ = [('dwSize', wintypes.DWORD), ('cntUsage', wintypes.DWORD),
                        ('th32ProcessID', wintypes.DWORD), ('th32DefaultHeapID', ctypes.c_size_t),
                        ('th32ModuleID', wintypes.DWORD), ('cntThreads', wintypes.DWORD),
                        ('th32ParentProcessID', wintypes.DWORD), ('pcPriClassBase', wintypes.LONG),
                        ('dwFlags', wintypes.DWORD), ('szExeFile', wintypes.WCHAR * 260)]

        kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)
        kernel32.CreateToolhelp32Snapshot.argtypes = (wintypes.DWORD, wintypes.DWORD)
        kernel32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
        kernel32.Process32FirstW.argtypes = (wintypes.HANDLE, ctypes.POINTER(Entry))
        kernel32.Process32NextW.argtypes = (wintypes.HANDLE, ctypes.POINTER(Entry))
        kernel32.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
        kernel32.OpenProcess.restype = wintypes.HANDLE
        kernel32.WaitForSingleObject.argtypes = (wintypes.HANDLE, wintypes.DWORD)
        kernel32.WaitForSingleObject.restype = wintypes.DWORD
        kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
        self.kernel32 = kernel32
        self.handles = []
        children = {}
        snapshot = kernel32.CreateToolhelp32Snapshot(self.TH32CS_SNAPPROCESS, 0)
        if snapshot in (None, wintypes.HANDLE(-1).value):
            return
        try:
            entry = Entry(dwSize=ctypes.sizeof(Entry))
            found = kernel32.Process32FirstW(snapshot, ctypes.byref(entry))
            while found:
                children.setdefault(entry.th32ParentProcessID, []).append(entry.th32ProcessID)
                found = kernel32.Process32NextW(snapshot, ctypes.byref(entry))
        finally:
            kernel32.CloseHandle(snapshot)
        members, index = [pid], 0
        while index < len(members):
            members.extend(child for child in children.get(members[index], ()) if child not in members)
            index += 1
        for member in members:
            handle = kernel32.OpenProcess(self.SYNCHRONIZE | self.PROCESS_QUERY_LIMITED_INFORMATION, False, member)
            if handle:  # a member that has already exited cannot be opened, and needs no wait
                self.handles.append(handle)

    def wait(self, seconds):
        """True once every member has exited; False if one is still running after ``seconds``."""
        deadline = time.monotonic() + seconds
        for handle in self.handles:
            remaining = max(0, int((deadline - time.monotonic()) * 1000))
            if self.kernel32.WaitForSingleObject(handle, remaining) != 0:  # WAIT_OBJECT_0
                return False
        return True

    def close(self):
        for handle in self.handles:
            self.kernel32.CloseHandle(handle)
        self.handles = []

def stop(process):
    """Stop ``process`` and every process it started, and return once all of them have exited (or after
    TREE_EXIT_SECONDS). On Windows the venv launcher runs the dashboard's server as a separate child, and taskkill only
    starts the tree's termination: waiting for the launcher alone returned while the server still held its port, and
    the next start found the port occupied (sandbox drill, 7 Dec 2026)."""
    if process and process.poll() is None:
        tree = None
        if os.name == 'nt':
            try:
                tree = ProcessTree(process.pid)
            except Exception:  # never a reason not to stop the dashboard
                logging.exception('Could not list dashboard pid %s\'s process tree', process.pid)
        try:
            if os.name == 'nt':
                subprocess.run(['taskkill.exe', '/PID', str(process.pid), '/T', '/F'],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
            if process.poll() is None:
                process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=10)
            if tree and not tree.wait(TREE_EXIT_SECONDS):
                logging.warning('Part of dashboard pid %s\'s process tree was still running %ss after it was stopped',
                                process.pid, TREE_EXIT_SECONDS)
        finally:
            if tree:
                tree.close()

def port_free(port, seconds=0):
    """True once nothing answers on loopback ``port``; False if something still does after ``seconds``."""
    started = time.monotonic()
    waited = False
    while True:
        with socket.socket() as probe:
            if probe.connect_ex(('127.0.0.1', port)) != 0:
                if waited:
                    logging.info('Loopback port %s was released after %.1fs', port, time.monotonic() - started)
                return True
        if time.monotonic() - started >= seconds:
            return False
        waited = True
        time.sleep(0.25)

def listen(name, port, config, output, port_wait=0):
    """Start release ``name`` on ``port`` and return its process once it passes the health checks. ``port_wait`` is
    how long the port may take to be released first: the supervisor passes PORT_RELEASE_SECONDS right after it stopped
    its own dashboard, which can answer for a moment longer. Whatever still answers after that is refused, so a
    release never starts on top of a listener that is not its own."""
    release(name)
    if not port_free(port, port_wait):
        raise PortOccupied(f'Loopback port {port} is already occupied')
    process = spawn(name, port, config, output)
    deadline = time.monotonic() + 30
    last_error = None
    while process.poll() is None and time.monotonic() < deadline:
        try:
            health(port, config)
            logging.info('Healthy release=%s port=%s pid=%s', name, port, process.pid)
            return process
        except Exception as error:
            last_error = error
            time.sleep(1)
    stop(process)
    raise RuntimeError(f'Startup failed: {name}, exit={process.returncode}, probe={last_error}')

def code_fingerprint(folder):
    """Git blob ids (LF-normalised) of a resume_bot folder's modules: the same ids the watcher reports as its code
    (resume_bot.pipeline.CODE in .resume-bot-health.json)."""
    out = {}
    for path in sorted(Path(folder).glob('*.py')):
        data = path.read_bytes().replace(b'\r\n', b'\n')
        out[path.name] = hashlib.sha1(b'blob %d\0' % len(data) + data).hexdigest()
    return out

def matches_watcher(name, config):
    """True when release ``name`` runs the watcher's resume_bot code. The dashboard prepares resumes only while it
    and the watcher run the same code (automation_ready), so a rollback to a release that differs keeps the site up
    but leaves every new resume at "Submission saved" (live: 27 Nov - 2 Dec 2026). A release without its own
    resume_bot imports the watcher's, so it always matches."""
    try:
        bundled = release(name) / 'resume_bot'
        if not bundled.is_dir():
            return True
        ours = code_fingerprint(bundled)
        return bool(ours) and ours == code_fingerprint(Path(config['project_root']) / 'resume_bot')
    except (OSError, KeyError, ValueError, RuntimeError):
        return False

def service(port, config, output):
    process = None
    running = ''
    failures = 0
    start_failures = 0  # consecutive failed starts of the selected release
    try:
        while True:
            state = read(CONTROL)
            requested = state.get('pending')
            selected = requested or state['active']
            if not process or process.poll() is not None or running != selected:
                if process and process.poll() is not None:
                    logging.warning('Dashboard exited with code %s; restarting', process.returncode)
                ours = process is not None  # the port may still be held by the dashboard stopped here
                stop(process)
                process = None
                try:
                    process = listen(selected, port, config, output,
                                     port_wait=PORT_RELEASE_SECONDS if ours else 0)
                except Exception as error:
                    logging.exception('Dashboard failed to start')
                    # Every release fails while something else holds the port: no reason to roll the active one back.
                    if not isinstance(error, PortOccupied):
                        start_failures += 1
                    previous = state.get('previous')
                    if requested:
                        write(CONTROL, {'active': state['active'], 'previous': previous})
                        logging.warning('Rolled back failed upgrade to %s', state['active'])
                        start_failures = 0
                    elif previous and previous != selected and start_failures >= START_FAILURES:
                        if matches_watcher(previous, config):
                            write(CONTROL, {'active': previous, 'previous': None})
                            logging.warning('Rolled back failed active release to %s', previous)
                            start_failures = 0
                        elif start_failures == START_FAILURES:
                            logging.error('Not rolling back to %s: its resume_bot differs from the watcher\'s, so '
                                          'no resume would be prepared. Retrying %s.', previous, selected)
                    time.sleep(5)
                    continue
                running = selected
                failures = 0
                start_failures = 0
                if requested:
                    write(CONTROL, {'active': running, 'previous': state['active']})
                    logging.info('Promoted %s; rollback release=%s', running, state['active'])
            try:
                health(port, config)
                failures = 0
            except Exception:
                failures += 1
                if failures >= HEALTH_FAILURES:
                    logging.exception('Dashboard health failed %s times in a row; restarting', failures)
                    stop(process)
                    failures = 0
                else:
                    logging.warning('Dashboard health check %s/%s failed: %s', failures, HEALTH_FAILURES,
                                    sys.exc_info()[1])
            time.sleep(5)
    finally:
        stop(process)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('command', choices=('run', 'check', 'verify', 'select', 'rollback', 'config'))
    parser.add_argument('release', nargs='?')
    parser.add_argument('--port', type=int, default=PORT)
    args = parser.parse_args()
    logging.basicConfig(filename=LOGS / 'supervisor.log', level=logging.INFO,
                        format='%(asctime)s %(levelname)s %(message)s', encoding='utf-8')
    raw = CONFIG.read_bytes()
    config = json.loads(raw.decode('utf-8-sig'))
    problems = config_problems(config)
    if args.command in ('check', 'config'):
        # Production as configured: every required setting, and the running supervisor started with this file.
        problems += loaded_problems()
        if problems:
            raise RuntimeError('dashboard-config.json: ' + '; '.join(problems))
        if args.command == 'config':
            print('dashboard-config.json has every required setting, and the running supervisor uses it.')
            return
        health(args.port, config)
        print('Home (the dashboard), JavaScript, CSS, the classic addresses, status, the origin JWT gate and the '
              'configuration passed.')
    elif args.command in ('rollback', 'select'):
        state = read(CONTROL)
        name = args.release if args.command == 'select' else state.get('previous')
        if not name or name == state['active']:
            parser.error('No different target release is available')
        release(name)
        write(CONTROL, {**state, 'pending': name})
        print(f'Selected {name}; supervisor will promote after health checks.')
    else:
        with (LOGS / 'dashboard.log').open('ab', buffering=0) as output:
            if args.command == 'verify':
                if args.port == PORT:
                    parser.error('Choose an alternate loopback port for preflight')
                if problems:  # a release is never verified, installed or deployed on an incomplete configuration
                    raise RuntimeError('dashboard-config.json: ' + '; '.join(problems))
                process = listen(args.release, args.port, config, output)
                try:
                    time.sleep(1)
                    health(args.port, config)
                    print(f'{args.release}: health checks passed on port {args.port}.')
                finally:
                    stop(process)
            else:
                for problem in problems:  # keep the site up, and say what is wrong at every start
                    logging.error('dashboard-config.json: %s', problem)
                write(LOADED, {'config_sha256': hashlib.sha256(raw).hexdigest(), 'pid': os.getpid(),
                               'started': time.time(), 'started_text': time.strftime('%Y-%m-%d %H:%M:%S'),
                               'automation_first': automation_first(config),
                               'operators': len(config.get('operator_accounts') or [])})
                service(args.port, config, output)

if __name__ == '__main__':
    try:
        main()
    except Exception:
        logging.exception('Supervisor failed')
        raise
