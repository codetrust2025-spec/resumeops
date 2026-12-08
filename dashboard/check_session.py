"""Browser acceptance: Cloudflare Access session expiry and dashboard restarts never lose work or create duplicate
jobs on the dashboard (Create Resume). Expiry is simulated at the browser edge exactly as Access answers an expired
background request: 401 when X-Requested-With is sent, otherwise a redirect to the team domain.

Until December 2026 this checked the classic nine-step builder; the one dashboard replaced it, with the same
guarantees: a submission made while signed out is kept in this browser and sent once after sign-in (in another tab, or
in this one when pop-ups are blocked), a restarted dashboard's new request token is picked up without a reload, a reload
sends a kept submission, and a download refused by Access resumes after sign-in.
"""
import json
import re
import sqlite3
import sys
import tempfile
import threading
import time
from contextlib import closing
from http.server import ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import expect, sync_playwright
from resume_dashboard import Workspace, handler

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
GENERATE = re.compile(r'^(?:Create|Generate) Resume$')


def main():
    from resume_bot.pipeline import CODE
    from resume_bot.storage import write_json
    temp = Path(tempfile.mkdtemp(prefix='resumeops-session-'))
    workspace = Workspace(temp, code_root=ROOT)
    # The resume builder is "ready" (so the dashboard takes submissions) but the queue is paused: jobs are saved, and
    # nothing is prepared, so this check never reaches a model.
    write_json(workspace.inbox / '.resume-bot-health.json', {'last_scan': time.time(), 'code': CODE})
    (workspace.root / '.resumeops-queue-paused').write_text('{}', encoding='utf-8')
    server = ThreadingHTTPServer(('127.0.0.1', 0), handler(workspace, '', 'token-1'))
    url = f'http://127.0.0.1:{server.server_port}'
    server.RequestHandlerClass = handler(workspace, url, 'token-1')
    threading.Thread(target=server.serve_forever, daemon=True).start()
    expired = {'mode': None}   # None | '401' | 'redirect'
    hits = {'expired': 0}

    def jobs():
        database = workspace.root / '.resumeops-automation.sqlite3'
        if not database.is_file():
            return 0
        with closing(sqlite3.connect(database)) as db:
            return db.execute('SELECT COUNT(*) FROM automation').fetchone()[0]

    def wait_for_jobs(count, page, timeout=20):
        # Wait through Playwright, never time.sleep: the edge below is a Python route handler, and the synchronous API
        # runs it only while Python is inside a Playwright call, so a plain sleep would hold every request at the edge.
        deadline = time.monotonic() + timeout
        while jobs() != count and time.monotonic() < deadline:
            page.wait_for_timeout(100)
        assert jobs() == count, (jobs(), count, page.evaluate(
            '''async () => ({status: document.getElementById('auto-status')?.innerText,
                             banner: document.getElementById('auth-banner')?.innerText,
                             pending: Boolean(await ResumeRecovery.read('automation-pending')),
                             url: location.href})'''), expired)
        page.wait_for_timeout(1500)  # and no duplicate follows
        assert jobs() == count, (jobs(), count)

    def edge(route):
        """Stand-in for the Cloudflare Access edge in front of the dashboard."""
        request = route.request
        if expired['mode'] and '/auth/renewed' not in request.url:
            hits['expired'] += 1
            if expired['mode'] == '401' and request.headers.get('x-requested-with') == 'XMLHttpRequest':
                return route.fulfill(status=401, body='')
            return route.fulfill(status=302, headers={'Location': 'https://example-team.cloudflareaccess.com/cdn-cgi/access/login'})
        if '/auth/renewed' in request.url:
            expired['mode'] = None   # signing in at the team domain renews the session
        if '/api/artifact?key=session-test' in request.url:
            return route.fulfill(status=200, content_type='application/pdf', body=b'%PDF-1.7 session test')
        return route.continue_()

    def fill(page, text):
        page.get_by_label('Target Role').fill('Full Stack Developer')
        page.locator('#auto-file').set_input_files({'name': 'resume.txt', 'mimeType': 'text/plain',
                                                    'buffer': (text + ' ') .encode() * 12})
        page.locator('#auto-consent').check()

    def kept(page):
        """Wait until this browser keeps the submission. The sign-in banner is no proof of that: the page's own refresh
        (every 1.3 s) can meet the expired session before Generate has read the file and saved it."""
        page.wait_for_function("ResumeRecovery.read('automation-pending').then(Boolean)", timeout=10000)

    results = {}
    csp = []

    def check_csp(message):
        if 'Content Security Policy' in message.text:
            csp.append(message.text)
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        context = browser.new_context(viewport={'width': 1280, 'height': 900})
        context.route(url + '/**', edge)
        context.on('console', check_csp)
        page = context.new_page()
        errors = []
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.goto(url)
        expect(page.locator('#ai-form')).to_be_visible()

        # 1. The session expires (Access 401) before Generate: nothing is sent, the submission is kept, and signing in
        # (another tab) sends it once.
        fill(page, 'Session Expiry Example, Python developer at Example Labs since 2021.')
        expired['mode'] = '401'
        page.get_by_role('button', name=GENERATE).click()
        expect(page.locator('#auth-banner')).to_be_visible(timeout=10000)
        expect(page.locator('#auth-banner')).to_contain_text('resume your saved work')
        assert jobs() == 0, 'queued while signed out'
        kept(page)  # the submission is kept while signed out
        with context.expect_page() as popup:
            page.get_by_role('button', name='Sign in again').click()
        popup.value.wait_for_load_state()
        expect(page.locator('#auth-banner')).to_have_count(0, timeout=15000)
        wait_for_jobs(1, page)
        page.wait_for_function("ResumeRecovery.read('automation-pending').then(work => !work)")
        results['one_job_after_401_renewal'] = True

        # 2. Expired as a redirect (Access sends the browser to the team domain): exactly one job after sign-in.
        fill(page, 'Redirect Expiry Example, Java developer at Example Works since 2019.')
        expired['mode'] = 'redirect'
        page.get_by_role('button', name=GENERATE).click()
        expect(page.locator('#auth-banner')).to_be_visible(timeout=10000)
        kept(page)
        assert jobs() == 1, 'queued while signed out'
        with context.expect_page():
            page.get_by_role('button', name='Sign in again').click()
        wait_for_jobs(2, page)
        results['one_job_after_redirect_renewal'] = True

        # 3. Dashboard restarted (new request token) while the page stays open: no reload needed.
        server.RequestHandlerClass = handler(workspace, url, 'token-2')
        fill(page, 'Token Rotation Example, data engineer at Example Analytics since 2020.')
        page.get_by_role('button', name=GENERATE).click()
        wait_for_jobs(3, page)
        assert page.evaluate('ResumeAuth.token') == 'token-2'
        results['token_rotation'] = 'recovered without reload'

        # 4. A reload (or a sign-in that replaced the tab) sends the kept submission, once.
        fill(page, 'Reload Example, QA engineer at Example Testing since 2018.')
        expired['mode'] = '401'
        page.get_by_role('button', name=GENERATE).click()
        expect(page.locator('#auth-banner')).to_be_visible(timeout=10000)
        kept(page)
        assert jobs() == 3, 'queued while signed out'
        expired['mode'] = None  # signed in elsewhere; this tab is reloaded
        page.reload()
        wait_for_jobs(4, page)
        page.wait_for_function("ResumeRecovery.read('automation-pending').then(work => !work)")
        results['kept_submission_sent_after_reload'] = True

        # 5. A download refused by Access resumes after sign-in.
        expired['mode'] = '401'
        page.evaluate('''() => {
            const action = {url: '/api/artifact?key=session-test', name: 'session-test.pdf'};
            ResumeRecovery.put('automation-download', action)
              .then(() => ResumeRecovery.download(action, 'automation-download'));
        }''')
        expect(page.locator('#auth-banner')).to_be_visible(timeout=10000)
        with page.expect_download(timeout=20000) as download:
            with context.expect_page():
                page.get_by_role('button', name='Sign in again').click()
        assert download.value.suggested_filename == 'session-test.pdf'
        assert download.value.path().read_bytes() == b'%PDF-1.7 session test'
        page.wait_for_function("ResumeRecovery.read('automation-download').then(action => !action)")
        results['download_after_expiry'] = True

        # Artifact downloads get a two-minute request deadline, unlike ordinary API calls.
        with page.expect_download(timeout=20000) as download:
            timeouts = page.evaluate('''async () => {
                const original = AbortSignal.timeout;
                const observed = [];
                AbortSignal.timeout = ms => { observed.push(ms); return original(ms); };
                try {
                    const action = {url: '/api/session', name: 'download-timeout-probe.json'};
                    await ResumeRecovery.put('timeout-probe', action);
                    await ResumeRecovery.download(action, 'timeout-probe');
                    return observed;
                } finally {
                    AbortSignal.timeout = original;
                }
            }''')
        download.value.cancel()
        assert 120000 in timeouts, timeouts
        results['download_timeout_120s'] = True

        # 6. Pop-ups blocked: sign in in this same tab, which returns to the dashboard and sends the kept submission.
        # An account has at most four resumes in progress (a fifth is kept and retried, HTTP 429), and the paused queue
        # still holds the four above: clear them first.
        with closing(sqlite3.connect(workspace.root / '.resumeops-automation.sqlite3')) as db, db:
            db.execute('DELETE FROM automation')
        same_context = browser.new_context()
        same_context.route(url + '/**', edge)
        same_context.on('console', check_csp)
        same = same_context.new_page()
        same.on('pageerror', lambda error: errors.append(str(error)))
        same.add_init_script('window.open = () => null')
        same.goto(url)
        fill(same, 'Blocked Popup Example, Go developer at Example Cloud since 2022.')
        expired['mode'] = '401'
        same.get_by_role('button', name=GENERATE).click()
        expect(same.locator('#auth-banner')).to_be_visible(timeout=10000)
        kept(same)  # before this tab leaves for the sign-in page
        assert jobs() == 0
        same.get_by_role('button', name='Sign in again').click()
        same.wait_for_url(url + '/', timeout=20000)
        wait_for_jobs(1, same)
        same.wait_for_function("ResumeRecovery.read('automation-pending').then(work => !work)")
        results['blocked_popup_same_tab_renewal'] = 'returned to the dashboard and sent once'
        assert not csp, csp

        assert not errors, errors
        results['expired_requests_answered_by_edge'] = hits['expired']
        browser.close()
    server.shutdown()
    server.RequestHandlerClass.stop_imports()
    server.server_close()
    print(json.dumps(results, indent=1))
    print('Session acceptance passed: 401 and redirect expiry, token rotation, a kept submission sent after reload, '
          'download recovery, same-tab sign-in, no duplicates.')


if __name__ == '__main__':
    main()
