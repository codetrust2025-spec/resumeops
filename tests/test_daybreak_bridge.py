"""The /apply form's Naukri section hands the login to Daybreak like the Operations Data Room does: signed requests,
worker keys pinned by fingerprint, the password sealed for Daybreak's computers only (never stored here), no takeover
of a Daybreak account someone else set up, a bounded number of sign-in attempts, and the sign-in outcome shown to the
candidate. Daybreak is a local stand-in (fake_daybreak.py); every candidate is fictional; no Naukri request is made."""
import base64
import json
import os
import sys
import tempfile
import threading
import time
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.primitives.asymmetric.rsa import RSAPublicNumbers
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'dashboard'))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from automation_jobs import AutomationJobs  # noqa: E402
from daybreak_bridge import (BridgeError, DaybreakBridge, outcome, signed_message, worker_fingerprint,  # noqa: E402
                             worker_key_problem)
from fake_daybreak import FakeDaybreak  # noqa: E402
from resume_dashboard import DashboardServer, Workspace, handler  # noqa: E402
from test_intake import form as application, key  # noqa: E402

SESSION = 'browser-session-0123456789ab'


def seal(slot, password):
    """What apply.js's sealFor produces (the browser's WebCrypto), for these server-side tests."""
    meta = {'version': 1, 'candidateId': slot['candidateId'], 'workerId': slot['workerId'], 'enrollmentId': slot['id'],
            'keyId': slot['keyId'], 'email': slot['email'], 'expiresAt': slot['expiresAt']}
    n = int.from_bytes(base64.urlsafe_b64decode(slot['publicKey']['n'] + '=='), 'big')
    target = RSAPublicNumbers(65537, n).public_key()
    raw, iv = AESGCM.generate_key(bit_length=256), os.urandom(12)
    ciphertext = AESGCM(raw).encrypt(iv, json.dumps({'password': password}).encode(),
                                     json.dumps(meta, separators=(',', ':')).encode())
    wrapped = target.encrypt(raw, padding.OAEP(mgf=padding.MGF1(algorithm=hashes.SHA256()), algorithm=hashes.SHA256(),
                                               label=None))
    b64 = lambda data: base64.b64encode(data).decode()  # noqa: E731
    return {**meta, 'iv': b64(iv), 'wrappedKey': b64(wrapped), 'ciphertext': b64(ciphertext)}


class Setup:
    """A workspace, its bridge, and a fake Daybreak that pins the bridge's public key."""

    def __init__(self, test, approve=True):
        temp = tempfile.TemporaryDirectory()
        test.addCleanup(temp.cleanup)
        self.workspace = Workspace(Path(temp.name), code_root=ROOT)
        self.jobs = AutomationJobs(self.workspace)
        self.bridge = DaybreakBridge(self.workspace.root, self.jobs.connection)
        self.daybreak = FakeDaybreak(self.bridge.public_key())
        test.addCleanup(self.daybreak.close)
        (self.workspace.root / '.resumeops-daybreak.json').write_text(json.dumps({'url': self.daybreak.url}))
        if approve:
            for worker in self.daybreak.workers:
                self.bridge.approve(worker.key_id, worker_fingerprint(worker.jwk), worker.id, worker.name)

    def connect(self, email='kiran.naukri@example.com', password='Naukri#Pass1', session=SESSION, name='Kiran Example'):
        prepared = self.bridge.prepare(session, name, email)
        envelopes = [seal(slot, password) for slot in prepared['deliveries']]
        self.bridge.commit(session, prepared['candidate']['id'], envelopes)
        return prepared['candidate']['id']


class BridgeTests(unittest.TestCase):
    def test_requests_are_signed_with_a_key_kept_on_this_machine(self):
        s = Setup(self)
        key_file = s.workspace.root / '.resumeops-daybreak-intake.key'
        self.assertEqual(len(key_file.read_bytes()), 32)
        self.assertEqual(DaybreakBridge(s.workspace.root, s.jobs.connection).public_key(), s.bridge.public_key())
        self.assertEqual(signed_message('POST', '/api/credentials', '1', 'n', b'{}'),
                         b'daybreak-operations-intake-v1\nPOST\n/api/credentials\n1\nn\n'
                         b'44136fa355b3678a1146ad16f7e8649e94fb4fc21fe77e8310c060f61caaff8a')
        # Daybreak refuses anyone else's signature.
        other = tempfile.TemporaryDirectory()
        self.addCleanup(other.cleanup)
        stranger = FakeDaybreak(DaybreakBridge(Path(other.name), s.jobs.connection).public_key())
        self.addCleanup(stranger.close)
        with patch.dict(os.environ, {'RESUMEOPS_DAYBREAK_URL': stranger.url}):
            with self.assertRaises(BridgeError) as refused:
                s.bridge.status()
        self.assertIn('authorization failed', str(refused.exception))

    def test_the_section_stays_off_until_the_operator_approves_the_computers_keys(self):
        s = Setup(self, approve=False)
        self.assertFalse(s.bridge.enabled())
        with self.assertRaises(BridgeError):
            s.bridge.prepare(SESSION, 'Kiran Example', 'kiran.naukri@example.com')
        self.assertNotIn('prepare', s.daybreak.calls, 'nothing is created in Daybreak while it is off')
        worker = s.daybreak.workers[0]
        with self.assertRaises(BridgeError):
            s.bridge.approve(worker.key_id, 'not-a-fingerprint', worker.id)
        s.bridge.approve(worker.key_id, worker_fingerprint(worker.jwk), worker.id, worker.name)
        self.assertTrue(s.bridge.enabled())
        # Only one of the two computers is approved: nothing is offered for sealing.
        with self.assertRaises(BridgeError) as refused:
            s.bridge.prepare(SESSION, 'Kiran Example', 'kiran.naukri@example.com')
        self.assertIn('not approved', str(refused.exception))

    def test_a_changed_computer_key_is_refused_before_anything_is_sealed(self):
        s = Setup(self)
        replaced = FakeDaybreak(s.bridge.public_key())  # the same computers' ids with new keys
        self.addCleanup(replaced.close)
        for old, new in zip(s.daybreak.workers, replaced.workers):
            new.id, new.key_id = old.id, old.key_id
        (s.workspace.root / '.resumeops-daybreak.json').write_text(json.dumps(
            {**json.loads((s.workspace.root / '.resumeops-daybreak.json').read_text()), 'url': replaced.url}))
        with self.assertRaises(BridgeError) as refused:
            s.bridge.prepare(SESSION, 'Kiran Example', 'kiran.naukri@example.com')
        self.assertIn('not approved', str(refused.exception))
        with closing(s.jobs.connection()) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM naukri_links').fetchone()[0], 0)

    def test_worker_keys_must_be_rsa_3072_encryption_keys(self):
        s = Setup(self)
        jwk = s.daybreak.workers[0].jwk
        self.assertIsNone(worker_key_problem(jwk))
        self.assertIn('private', worker_key_problem({**jwk, 'd': 'x'}))
        self.assertIn('encryption', worker_key_problem({**jwk, 'key_ops': ['encrypt', 'decrypt']}))
        self.assertIn('RSA-2048', worker_key_problem({**jwk, 'n': jwk['n'][:342]}))
        # The fingerprint ignores member order (the Data Room shows the same value).
        self.assertEqual(worker_fingerprint(jwk), worker_fingerprint(dict(reversed(list(jwk.items())))))

    def test_the_password_reaches_only_daybreaks_computers(self):
        s = Setup(self)
        profile = s.connect(password='Naukri#Pass1')
        self.assertEqual(sorted((p, w, pw) for p, w, pw in s.daybreak.opened),
                         [(profile, 'Jagadeesh', 'Naukri#Pass1'), (profile, 'RTX 4060', 'Naukri#Pass1')])
        self.assertEqual(s.daybreak.calls, ['operations_status', 'prepare', 'commit'])
        candidate = s.daybreak.roster[profile]
        self.assertEqual((candidate['name'], candidate['email']), ('Kiran Example', 'kiran.naukri@example.com'))
        # Nothing on this machine holds the password or an envelope.
        for path in s.workspace.root.rglob('*'):
            if path.is_file():
                self.assertNotIn(b'Naukri#Pass1', path.read_bytes(), path)
                self.assertNotIn(b'ciphertext', path.read_bytes(), path)

    def test_envelopes_must_be_exactly_the_offered_deliveries(self):
        s = Setup(self)
        prepared = s.bridge.prepare(SESSION, 'Kiran Example', 'kiran.naukri@example.com')
        profile = prepared['candidate']['id']
        envelopes = [seal(slot, 'pw') for slot in prepared['deliveries']]
        for bad in ([envelopes[0]], [envelopes[0], envelopes[0]], [{**envelopes[0], 'email': 'x@example.com'},
                                                                   envelopes[1]],
                    [{**envelopes[0], 'extra': 1}, envelopes[1]]):
            with self.assertRaises(BridgeError):
                s.bridge.commit(SESSION, profile, bad)
        with self.assertRaises(BridgeError):
            s.bridge.commit('another-browser-session-01', profile, envelopes)  # not prepared by this browser
        self.assertNotIn('commit', s.daybreak.calls)
        s.bridge.commit(SESSION, profile, envelopes)
        self.assertEqual(s.daybreak.calls[-1], 'commit')

    def test_an_account_someone_else_set_up_is_never_replaced(self):
        s = Setup(self)
        profile = s.connect(email='kiran.naukri@example.com', session=SESSION)
        with self.assertRaises(BridgeError) as refused:
            s.bridge.prepare('stranger-browser-session-01', 'Someone Else', 'Kiran.Naukri@example.com ')
        self.assertEqual(refused.exception.field, 'naukri_email')
        self.assertIn('already connected', str(refused.exception))
        # The browser that set it up may correct the password (the same Daybreak candidate) ...
        again = s.bridge.prepare(SESSION, 'Kiran Example', 'kiran.naukri@example.com')
        self.assertEqual(again['candidate']['id'], profile)
        # ... and so may the application's own private key from another device.
        other = s.bridge.prepare('phone-browser-session-0001', 'Kiran Example', 'kiran.naukri@example.com',
                                 allowed_profile=profile)
        self.assertEqual(other['candidate']['id'], profile)
        self.assertEqual(len(s.daybreak.roster), 1)

    def test_an_address_added_to_daybreak_meanwhile_is_not_taken_over(self):
        # The candidate list said the address was new, but Daybreak had it by the time prepare arrived (the Data
        # Room, or another form, added it in between): Daybreak answers "updated", and nothing is offered for sealing.
        s = Setup(self)
        real = s.daybreak.status
        def stale(request):
            view = real(request)
            view['roster'] = []
            return view
        s.daybreak.connect_elsewhere = s.connect(email='raced@example.com', session='first-browser-session-001')
        with patch.object(s.daybreak, 'status', stale):
            with self.assertRaises(BridgeError) as refused:
                s.bridge.prepare('second-browser-session-01', 'Someone Else', 'raced@example.com')
        self.assertEqual((refused.exception.status, refused.exception.field), (409, 'naukri_email'))
        self.assertIsNone(s.bridge.link('second-browser-session-01', s.daybreak.connect_elsewhere))

    def test_sign_in_attempts_are_limited_so_naukri_does_not_lock_the_account(self):
        s = Setup(self)
        for _ in range(3):
            s.bridge.prepare(SESSION, 'Kiran Example', 'kiran.naukri@example.com')
        with self.assertRaises(BridgeError) as refused:
            s.bridge.prepare(SESSION, 'Kiran Example', 'kiran.naukri@example.com')
        self.assertEqual(refused.exception.status, 429)
        # A new browser cannot reset the count for the same address.
        with self.assertRaises(BridgeError):
            s.bridge.prepare('fresh-browser-session-0001', 'Kiran Example', 'kiran.naukri@example.com')
        with closing(s.jobs.connection()) as db, db:
            db.execute("UPDATE naukri_links SET attempts='[1]'")  # a day later
        s.bridge.prepare(SESSION, 'Kiran Example', 'kiran.naukri@example.com')

    def test_the_candidate_sees_how_the_read_only_sign_in_went(self):
        s = Setup(self)
        profile = s.connect()
        self.assertEqual(s.bridge.state(SESSION, profile)['state'], 'delivering')
        s.daybreak.collect(profile)
        s.bridge.cache.clear()
        self.assertEqual(s.bridge.state(SESSION, profile)['state'], 'signing_in')
        s.daybreak.sign_in(profile, 'attention', 'login')
        s.bridge.cache.clear()
        result = s.bridge.state(SESSION, profile)
        self.assertEqual(result['state'], 'rejected')
        self.assertIn('did not accept this password', result['message'])
        # A corrected password: only the sign-in after it counts.
        time.sleep(0.01)
        s.connect()
        s.daybreak.collect(profile)
        self.assertEqual(s.bridge.state(SESSION, profile)['state'], 'signing_in')
        s.daybreak.sign_in(profile)
        s.bridge.cache.clear()
        self.assertEqual(s.bridge.state(SESSION, profile),
                         {'state': 'connected', 'message': 'Naukri login verified. Your account is connected to Daybreak.'})
        self.assertEqual(s.bridge.state('another-browser-session-01', profile)['state'], 'none')

    def test_outcomes_for_every_sign_in_result(self):
        offered = [{'id': 'd1', 'expiresAt': 2000}]
        roster = [{'id': 'p', 'email': 'a@example.com'}]
        base = {'roster': roster, 'deliveries': [{'id': 'd1', 'receipt_at': 1}], 'evidence': []}
        run = lambda **kw: {'profile_id': 'p', 'kind': 'connect', 'same_account': 1, 'completed_at': 'x', **kw}  # noqa: E731
        cases = [({'deliveries': [{'id': 'd1', 'receipt_at': None}]}, 1000, 'delivering'),
                 ({'deliveries': [{'id': 'd1', 'receipt_at': None}]}, 3000, 'expired'),
                 ({}, 1000, 'signing_in'),
                 ({'evidence': [run(state='success')]}, 1000, 'connected'),
                 ({'evidence': [run(state='skipped', result_code='unchanged')]}, 1000, 'connected'),
                 ({'evidence': [run(state='success', same_account=0)]}, 1000, 'signing_in'),
                 ({'evidence': [run(state='attention', result_code='login')]}, 1000, 'rejected'),
                 ({'evidence': [run(state='attention', result_code='identity')]}, 1000, 'rejected'),
                 ({'evidence': [run(state='attention', result_code='challenge')]}, 1000, 'team'),
                 ({'evidence': [run(state='attention', result_code='restricted')]}, 1000, 'team'),
                 ({'roster': []}, 1000, 'team')]
        for change, now, expected in cases:
            self.assertEqual(outcome({**base, **change}, 'p', 'a@example.com', offered, now)['state'], expected, change)


class FormTests(unittest.TestCase):
    """The public endpoints and what is stored with an application."""
    WEB = 'https://resumeops.test'

    def setUp(self):
        self.s = Setup(self)
        self.server = DashboardServer(('127.0.0.1', 0), handler(self.s.workspace, '', 'token'))
        self.origin = f'http://127.0.0.1:{self.server.server_port}'
        self.server.RequestHandlerClass = handler(self.s.workspace, self.origin, 'token', web_origin=self.WEB)
        (self.s.workspace.root / '.resumeops-queue-paused').write_text('{}')
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.RequestHandlerClass.stop_imports)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def call(self, path, body=None, headers=None):
        merged = {'Host': 'resumeops.test', 'X-Forwarded-Proto': 'https', 'Cf-Connecting-IP': '203.0.113.9'}
        if body is not None:
            merged.update({'Content-Type': 'application/json', 'Origin': self.WEB})
        merged.update(headers or {})
        request = Request(self.origin + path, data=None if body is None else json.dumps(body).encode(), headers=merged)
        try:
            with urlopen(request, timeout=30) as response:
                return response.status, json.loads(response.read())
        except HTTPError as error:
            return error.code, json.loads(error.read())

    def stored(self, candidate):
        with closing(self.s.jobs.connection()) as db:
            return json.loads(db.execute('SELECT form FROM intake WHERE candidate=?', (candidate,)).fetchone()[0])

    def verify_over_http(self, email='kiran.naukri@example.com', password='Naukri#Pass1', headers=None):
        status, prepared = self.call('/apply/api/naukri', {'action': 'prepare', 'session': SESSION,
                                                           'name': 'Kiran Example', 'email': email}, headers)
        self.assertEqual(status, 200, prepared)
        self.assertNotIn('d', prepared['deliveries'][0]['publicKey'], 'only public keys reach the browser')
        envelopes = [seal(slot, password) for slot in prepared['deliveries']]
        status, sent = self.call('/apply/api/naukri', {'action': 'commit', 'session': SESSION,
                                                       'profile': prepared['candidate']['id'], 'envelopes': envelopes})
        self.assertEqual((status, sent['state']), (200, 'delivering'), sent)
        return prepared['candidate']['id']

    def test_the_form_offers_the_section_once_set_up(self):
        self.assertEqual(self.call('/apply/api/config')[1]['naukri'], True)
        (self.s.workspace.root / '.resumeops-daybreak.json').write_text('{}')
        self.assertEqual(self.call('/apply/api/config')[1]['naukri'], False)

    def test_an_application_keeps_only_the_naukri_email_and_daybreak_candidate(self):
        profile = self.verify_over_http()
        status, state = self.call('/apply/api/naukri?' + f'session={SESSION}&profile={profile}')
        self.assertEqual((status, state['state']), (200, 'delivering'))
        choice = {'opted': True, 'email': 'kiran.naukri@example.com', 'profile': profile, 'state': 'delivering'}
        status, saved = self.call('/apply/api/submit', {
            'form': application(naukri=choice, naukri_password='Naukri#Pass1'), 'key': key(),
            'prefill_session': SESSION})
        self.assertEqual(status, 201, saved)
        form = self.stored(saved['candidate'])
        self.assertEqual(form['naukri'], {'email': 'kiran.naukri@example.com', 'profile': profile})
        self.assertNotIn('naukri_password', form)
        self.assertNotIn('Naukri#Pass1', json.dumps(form))

    def test_an_unverified_or_unticked_naukri_choice(self):
        # Ticked but never sent to Daybreak from this browser: the form says so at the email field.
        status, refused = self.call('/apply/api/submit', {'form': application(1, naukri={
            'opted': True, 'email': 'kiran.naukri@example.com', 'profile': '11111111-1111-4111-8111-111111111111'}),
            'key': key(), 'prefill_session': SESSION})
        self.assertEqual((status, refused['field']), (400, 'naukri_email'))
        profile = self.verify_over_http()
        status, refused = self.call('/apply/api/submit', {'form': application(1, naukri={
            'opted': True, 'email': 'other@example.com', 'profile': profile}), 'key': key(), 'prefill_session': SESSION})
        self.assertEqual((status, refused['field']), (400, 'naukri_email'), 'the email verified is the one kept')
        # Unticked: nothing about Naukri is stored.
        status, saved = self.call('/apply/api/submit', {'form': application(2, naukri={
            'opted': False, 'email': 'kiran.naukri@example.com', 'profile': profile}), 'key': key(),
            'prefill_session': SESSION})
        self.assertEqual(status, 201, saved)
        self.assertNotIn('naukri', self.stored(saved['candidate']))

    def test_a_correction_keeps_or_changes_the_connection_through_the_private_key(self):
        profile = self.verify_over_http()
        secret = key()
        choice = {'opted': True, 'email': 'kiran.naukri@example.com', 'profile': profile}
        status, saved = self.call('/apply/api/submit', {'form': application(naukri=choice), 'key': secret,
                                                        'prefill_session': SESSION})
        candidate = saved['candidate']
        # From another device (another browser session): the saved connection is kept as it is ...
        status, body = self.call('/apply/api/submit', {'form': application(location='Mumbai', naukri=choice),
                                                       'key': secret, 'candidate': candidate,
                                                       'prefill_session': 'phone-browser-session-0001'})
        self.assertEqual(status, 200, body)
        self.assertEqual(self.stored(candidate)['naukri']['profile'], profile)
        # ... and its password can be changed there, proven by the private key.
        status, body = self.call('/apply/api/naukri', {'action': 'prepare', 'session': 'phone-browser-session-0001',
                                                       'name': 'Kiran Example', 'email': 'kiran.naukri@example.com'},
                                 {'X-Candidate-Id': candidate, 'X-Candidate-Key': secret})
        self.assertEqual((status, body['candidate']['id']), (200, profile), body)
        # A stranger cannot.
        status, body = self.call('/apply/api/naukri', {'action': 'prepare', 'session': 'stranger-browser-session-01',
                                                       'name': 'Someone', 'email': 'kiran.naukri@example.com'})
        self.assertEqual((status, body['field']), (409, 'naukri_email'))

    def test_turnstile_guards_the_naukri_sign_in_once_turned_on(self):
        from intake import HumanCheck
        HumanCheck(self.s.workspace.root).configure('1x00000000000000000000AA', '1x0000000000000000000000000000000AA')
        status, body = self.call('/apply/api/naukri', {'action': 'prepare', 'session': SESSION, 'name': 'Kiran Example',
                                                       'email': 'kiran.naukri@example.com'})
        self.assertEqual((status, body.get('human_check')), (403, True))
        self.assertNotIn('prepare', self.s.daybreak.calls)
        with patch.object(HumanCheck, 'siteverify', return_value={'success': True, 'hostname': 'example.com'}):
            proof = {'X-Apply-Pass': self.call('/apply/api/verify', {'token': 'XXXX.DUMMY.TOKEN.XXXX'})[1]['pass']}
        self.verify_over_http(headers=proof)


if __name__ == '__main__':
    unittest.main()
