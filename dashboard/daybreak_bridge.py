"""The /apply form's Naukri section: hand a candidate's Naukri login to Daybreak the way the Operations Data Room does.

Daybreak (codetrust2025-spec/daybreak-naukri-morning-desk) keeps candidates' Naukri headlines fresh. Its intake for
outside systems is POST /api/credentials, signed with Ed25519 ("daybreak-operations-intake-v1"), with the actions
prepare (create the candidate and get each enrolled worker computer's public key), commit (the password sealed to
those keys) and operations_status (workers, candidate list, deliveries and sign-in evidence). ResumeOps uses exactly
that, with its own signing key, which a Daybreak release must pin before anything is accepted.

* The password never reaches this server: the candidate's browser seals it to each worker (apply.js, byte-compatible
  with Daybreak's sealCredential) and this server only relays the sealed envelopes.
* Worker keys are pinned here: a key the operator did not approve (by the same fingerprint the Data Room shows) is
  refused before the browser seals anything. With no approved worker the Naukri section stays hidden.
* A public form never touches a Daybreak account it did not create: an address already in Daybreak is refused unless
  this browser (or this application, through its private key) created that candidate.
* After the workers collect the password, Daybreak signs in to Naukri once, read-only, by itself; the form shows the
  outcome (connected, password rejected, or the ResumeOps team must finish the sign-in).

Operator set-up, on the production laptop:
    python dashboard/daybreak_bridge.py <workspace> public-key      # pin this in Daybreak (a Daybreak release)
    python dashboard/daybreak_bridge.py <workspace> workers         # fingerprints; compare with Data Room -> Daybreak
    python dashboard/daybreak_bridge.py <workspace> approve <key id> <fingerprint>
"""
import base64
import hashlib
import json
import os
import re
import secrets
import sys
import threading
import time
import urllib.error
import urllib.request
from contextlib import closing
from pathlib import Path

DEFAULT_URL = 'https://daybreak-naukri-morning-desk.codetrust2025.workers.dev'
SIGNED_PREFIX = 'daybreak-operations-intake-v1'
PATH = '/api/credentials'
CONFIG = '.resumeops-daybreak.json'
SIGNING_KEY = '.resumeops-daybreak-intake.key'
ATTEMPTS_PER_DAY = 3      # Naukri can lock an account after repeated wrong passwords
STATUS_CACHE_SECONDS = 8  # every status read is a D1 query in Daybreak; many polling browsers share it
EMAIL = re.compile(r'[^@\s]+@[^@\s]+\.[^@\s]+')
UUID = re.compile(r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}', re.I)
SESSION = re.compile(r'[A-Za-z0-9_-]{20,64}')
ENVELOPE_FIELDS = ('version', 'candidateId', 'workerId', 'enrollmentId', 'keyId', 'email', 'expiresAt')
PRIVATE_JWK_MEMBERS = frozenset({'d', 'p', 'q', 'dp', 'dq', 'qi', 'oth', 'k'})
# A worker's sign-in outcome (Daybreak's job result codes) as the candidate sees it.
OUTCOMES = {
    'login': ('rejected', 'Naukri did not accept this password. Check it and verify again.'),
    'identity': ('rejected', 'Naukri showed a different account for this email. Check the email and verify again.'),
    'credentials': ('team', 'The ResumeOps team will finish connecting your Naukri account.'),
    'challenge': ('team', 'Naukri asked for an extra check. The ResumeOps team will finish connecting your account.'),
    'restricted': ('team', 'Naukri restricted access to this account. The ResumeOps team will contact you.'),
}


class BridgeError(Exception):
    def __init__(self, message, status=409, field=None):
        super().__init__(message)
        self.status, self.field = status, field


def normalise_email(value):
    return str(value or '').strip().lower()


def _b64(data):
    return base64.b64encode(data).decode('ascii')


def _b64url_int(value):
    return int.from_bytes(base64.urlsafe_b64decode(value + '=' * (-len(value) % 4)), 'big')


def signed_message(method, path, timestamp, nonce, body):
    return '\n'.join([SIGNED_PREFIX, method.upper(), path, timestamp, nonce, hashlib.sha256(body).hexdigest()]).encode()


def worker_fingerprint(public_key):
    """sha256 of the worker's public JWK with its members sorted: the fingerprint the Data Room shows and the worker
    kit's machine-check prints as publicKeyCanonicalSha256, so the operator compares the same value everywhere."""
    jwk = json.loads(public_key) if isinstance(public_key, str) else public_key
    return hashlib.sha256(json.dumps(jwk, sort_keys=True, separators=(',', ':'), ensure_ascii=False)
                          .encode('utf-8')).hexdigest()


def worker_key_problem(public_key):
    """Why a worker key is not an RSA-3072 RSA-OAEP-256 encryption-only public key, or None."""
    jwk = json.loads(public_key) if isinstance(public_key, str) else public_key
    if not isinstance(jwk, dict):
        return 'the key is missing'
    if PRIVATE_JWK_MEMBERS & set(jwk):
        return 'the key carries private material'
    if jwk.get('kty') != 'RSA' or jwk.get('alg') not in (None, 'RSA-OAEP-256') or jwk.get('e') != 'AQAB':
        return 'the key is not an RSA-OAEP-256 key with the standard exponent'
    if jwk.get('key_ops') not in (None, ['encrypt']):
        return 'the key is not limited to encryption'
    try:
        bits = _b64url_int(str(jwk.get('n') or '')).bit_length()
    except (ValueError, TypeError):
        return 'the key modulus is unreadable'
    return None if bits == 3072 else f'the key is RSA-{bits}, not RSA-3072'


class DaybreakBridge:
    def __init__(self, root, connection):
        """``root``: the workspace (signing key and approvals live there, on this machine only). ``connection``: the
        automation database's connection factory (the per-browser links live in its naukri_links table)."""
        self.root = Path(root)
        self.connection = connection
        self.lock = threading.Lock()
        self.prepare_lock = threading.Lock()  # one Naukri address is never prepared by two browsers at once
        self.cache = {}
        with closing(connection()) as db, db:
            # One row per Daybreak candidate a browser session created: what it may verify again, how often it tried,
            # and which deliveries to follow. No password or envelope is ever stored here.
            db.execute('''CREATE TABLE IF NOT EXISTS naukri_links (
                session TEXT NOT NULL, profile TEXT NOT NULL, email TEXT NOT NULL, deliveries TEXT NOT NULL,
                since INTEGER NOT NULL, created REAL NOT NULL, committed REAL, attempts TEXT NOT NULL DEFAULT '[]',
                PRIMARY KEY(session, profile))''')
            db.execute('CREATE INDEX IF NOT EXISTS naukri_links_email ON naukri_links(email)')

    # Configuration ----------------------------------------------------------------------------------------------

    def config(self):
        try:
            data = json.loads((self.root / CONFIG).read_text(encoding='utf-8'))
        except (OSError, ValueError):
            data = {}
        return data if isinstance(data, dict) else {}

    def _save_config(self, data):
        path = self.root / CONFIG
        temporary = path.with_suffix('.tmp')
        temporary.write_text(json.dumps(data, indent=1), encoding='utf-8')
        temporary.replace(path)

    def url(self):
        return str(os.environ.get('RESUMEOPS_DAYBREAK_URL') or self.config().get('url') or DEFAULT_URL).rstrip('/')

    def approvals(self):
        workers = self.config().get('workers')
        return workers if isinstance(workers, dict) else {}

    def enabled(self):
        """The form offers the Naukri section only once the operator approved at least one worker key."""
        return bool(self.approvals())

    def approve(self, key_id, fingerprint, worker_id, name=''):
        if not UUID.fullmatch(str(key_id)) or not UUID.fullmatch(str(worker_id)) \
                or not re.fullmatch(r'[0-9a-f]{64}', str(fingerprint)):
            raise BridgeError('Give the key id, the worker id and the 64-character fingerprint exactly.', 400)
        data = self.config()
        data.setdefault('workers', {})[key_id] = {'fingerprint': fingerprint, 'worker_id': worker_id, 'name': name,
                                                  'approved': time.time()}
        self._save_config(data)

    def _signing_key(self):
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        path = self.root / SIGNING_KEY
        with self.lock:
            try:
                seed = path.read_bytes()
            except OSError:
                seed = b''
            if len(seed) != 32:
                seed = secrets.token_bytes(32)
                temporary = path.with_suffix('.tmp')
                temporary.write_bytes(seed)
                temporary.replace(path)
        return Ed25519PrivateKey.from_private_bytes(seed)

    def public_key(self):
        """What a Daybreak release pins to accept ResumeOps' requests (public; safe to show)."""
        from cryptography.hazmat.primitives import serialization
        return _b64(self._signing_key().public_key().public_bytes(serialization.Encoding.Raw,
                                                                  serialization.PublicFormat.Raw))

    # Daybreak ---------------------------------------------------------------------------------------------------

    def call(self, action, payload=None):
        """One signed POST to Daybreak's credentials route. Daybreak's refusal text is passed on."""
        body = json.dumps({'action': action, **(payload or {})}, separators=(',', ':'), ensure_ascii=False).encode()
        timestamp, nonce = str(int(time.time() * 1000)), secrets.token_hex(16)
        signature = self._signing_key().sign(signed_message('POST', PATH, timestamp, nonce, body))
        request = urllib.request.Request(self.url() + PATH, data=body, method='POST', headers={
            'Content-Type': 'application/json', 'X-Operations-Timestamp': timestamp, 'X-Operations-Nonce': nonce,
            'X-Operations-Signature': _b64(signature)})
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                result = json.loads(response.read() or b'{}')
        except urllib.error.HTTPError as error:
            try:
                detail = json.loads(error.read() or b'{}').get('error')
            except (ValueError, AttributeError):
                detail = None
            raise BridgeError(f'Daybreak refused: {detail or error.code}', 502 if error.code >= 500 else 409) from None
        except (OSError, ValueError):
            raise BridgeError('Daybreak could not be reached. Try again in a minute.', 503) from None
        if not isinstance(result, dict):
            raise BridgeError('Daybreak answered with something unexpected.', 502)
        return result

    def status(self, delivery_ids=(), since=None):
        payload = {'deliveryIds': list(delivery_ids)}
        if since is not None:
            payload['since'] = int(since)
        return self.call('operations_status', payload)

    # Links --------------------------------------------------------------------------------------------------------

    def _links(self, db, session=None, email=None):
        sql, args = 'SELECT * FROM naukri_links WHERE ', []
        if session is not None:
            sql, args = sql + 'session=?', [session]
        else:
            sql, args = sql + 'email=?', [email]
        return db.execute(sql, args).fetchall()

    def link(self, session, profile):
        with closing(self.connection()) as db:
            return db.execute('SELECT * FROM naukri_links WHERE session=? AND profile=?', (session, profile)).fetchone()

    def _attempts_today(self, rows):
        day = time.time() - 86400
        return sum(1 for row in rows for at in json.loads(row['attempts'] or '[]') if at > day)

    # Form steps ---------------------------------------------------------------------------------------------------

    def prepare(self, session, name, email, allowed_profile=None):
        """Create (or, for a candidate this browser or application created, update) the Daybreak candidate and return
        the approved worker keys the browser seals the password to. ``allowed_profile``: the Daybreak candidate the
        application's private key already owns (a correction from another device)."""
        if not isinstance(session, str) or not SESSION.fullmatch(session):
            raise BridgeError('Reload the page and try again.', 400)
        name = ' '.join(str(name or '').split())
        email = normalise_email(email)
        if not 2 <= len(name) <= 100:
            raise BridgeError('Enter your full name above first.', 400, 'full_name')
        if not EMAIL.fullmatch(email) or len(email) > 254:
            raise BridgeError('Enter the email you sign in to Naukri with.', 400, 'naukri_email')
        approvals = self.approvals()
        if not approvals:
            raise BridgeError('Naukri connection is not available right now.', 503)
        if not self.prepare_lock.acquire(timeout=60):
            raise BridgeError('Busy connecting other Naukri accounts. Try again in a minute.', 503)
        try:
            return self._prepare(session, name, email, approvals, allowed_profile)
        finally:
            self.prepare_lock.release()

    def _prepare(self, session, name, email, approvals, allowed_profile):
        with closing(self.connection()) as db:
            mine = self._links(db, session=session)
            others = self._links(db, email=email)
        if self._attempts_today(mine) >= ATTEMPTS_PER_DAY or self._attempts_today(others) >= ATTEMPTS_PER_DAY:
            raise BridgeError('Too many Naukri sign-in attempts today. Try again tomorrow, so Naukri does not lock '
                              'the account.', 429, 'naukri_email')
        owned = {row['profile'] for row in mine if row['email'] == email}
        if allowed_profile:
            owned.add(allowed_profile)
        roster = [row for row in self.status().get('roster') or [] if isinstance(row, dict)]
        existing = [row for row in roster if normalise_email(row.get('email')) == email]
        if len(existing) > 1:
            raise BridgeError('This Naukri account needs the ResumeOps team. Untick the Naukri option to continue.')
        request = {'name': name, 'email': email, 'consent': True}
        if existing:
            if existing[0].get('id') not in owned:
                # Never replace the password of a Daybreak account someone else set up.
                raise BridgeError('This Naukri account is already connected with ResumeOps. Untick the Naukri option, '
                                  'or ask the ResumeOps team to change it.', 409, 'naukri_email')
            request['id'] = existing[0]['id']
        else:
            request['create'] = True
        prepared = self.call('prepare', request)
        candidate = prepared.get('candidate') if isinstance(prepared.get('candidate'), dict) else {}
        slots = [slot for slot in prepared.get('deliveries') or [] if isinstance(slot, dict)]
        profile = str(candidate.get('id') or '')
        if 'create' in request and prepared.get('disposition') != 'imported':
            # Daybreak already had this address (added elsewhere since the list was read): never take it over.
            raise BridgeError('This Naukri account is already connected with ResumeOps. Untick the Naukri option, '
                              'or ask the ResumeOps team to change it.', 409, 'naukri_email')
        if not UUID.fullmatch(profile) or normalise_email(candidate.get('email')) != email or not slots \
                or ('id' in request and profile != request['id']) \
                or any(s.get('candidateId') != profile or s.get('email') != email for s in slots):
            raise BridgeError('Daybreak prepared a different candidate. Nothing was sent.', 502)
        offered = []
        for slot in slots:
            approval = approvals.get(str(slot.get('keyId') or ''))
            key = slot.get('publicKey')
            if not key or worker_key_problem(key) or not approval or approval.get('worker_id') != slot.get('workerId') \
                    or approval.get('fingerprint') != worker_fingerprint(key) or not UUID.fullmatch(str(slot.get('id'))):
                raise BridgeError('A Daybreak computer key is not approved here. Nothing was sent; the ResumeOps team '
                                  'has to approve it first.', 503)
            offered.append({'id': slot['id'], 'workerId': slot['workerId'], 'keyId': slot['keyId'], 'publicKey': key,
                            'candidateId': profile, 'email': email, 'expiresAt': int(slot['expiresAt'])})
        now = time.time()
        with closing(self.connection()) as db, db:
            row = db.execute('SELECT attempts FROM naukri_links WHERE session=? AND profile=?',
                             (session, profile)).fetchone()
            attempts = [at for at in json.loads(row['attempts']) if at > now - 86400] if row else []
            db.execute('INSERT INTO naukri_links(session, profile, email, deliveries, since, created, committed, '
                       'attempts) VALUES (?,?,?,?,?,?,NULL,?) ON CONFLICT(session, profile) DO UPDATE SET '
                       'email=excluded.email, deliveries=excluded.deliveries, since=excluded.since, committed=NULL, '
                       'attempts=excluded.attempts',
                       (session, profile, email, json.dumps(offered), int(now * 1000), now,
                        json.dumps(attempts + [now])))
        self.cache.pop((session, profile), None)
        return {'candidate': {'id': profile, 'email': email}, 'deliveries': offered}

    def commit(self, session, profile, envelopes):
        """Relay the sealed envelopes for exactly the deliveries prepare offered this browser."""
        row = self.link(session, profile) if isinstance(session, str) and isinstance(profile, str) else None
        if not row:
            raise BridgeError('Verify again: this sign-in was not prepared here.', 400)
        offered = {slot['id']: slot for slot in json.loads(row['deliveries'])}
        if not isinstance(envelopes, list) or len(envelopes) != len(offered):
            raise BridgeError('Verify again.', 400)
        clean = []
        for envelope in envelopes:
            slot = offered.get(envelope.get('enrollmentId')) if isinstance(envelope, dict) else None
            if not slot or set(envelope) != set(ENVELOPE_FIELDS) | {'iv', 'wrappedKey', 'ciphertext'} \
                    or envelope['version'] != 1 or envelope['candidateId'] != profile or envelope['email'] != row['email'] \
                    or envelope['workerId'] != slot['workerId'] or envelope['keyId'] != slot['keyId'] \
                    or envelope['expiresAt'] != slot['expiresAt'] \
                    or not all(isinstance(envelope[k], str) and len(envelope[k]) <= 16000
                               for k in ('iv', 'wrappedKey', 'ciphertext')):
                raise BridgeError('Verify again.', 400)
            clean.append({key: envelope[key] for key in (*ENVELOPE_FIELDS, 'iv', 'wrappedKey', 'ciphertext')})
        if {e['enrollmentId'] for e in clean} != set(offered):
            raise BridgeError('Verify again.', 400)
        if min(slot['expiresAt'] for slot in offered.values()) <= time.time() * 1000:
            raise BridgeError('That took too long. Verify again.', 400)
        self.call('commit', {'envelopes': clean})
        with closing(self.connection()) as db, db:
            db.execute('UPDATE naukri_links SET committed=? WHERE session=? AND profile=?', (time.time(), session, profile))
        self.cache.pop((session, profile), None)
        return {'state': 'delivering', 'message': 'Sent to Daybreak. Signing in to Naukri…'}

    def state(self, session, profile):
        """Where this browser's Naukri sign-in stands: delivering, signing_in, connected, rejected, team or expired."""
        row = self.link(session, profile) if isinstance(session, str) and isinstance(profile, str) else None
        if not row or not row['committed']:
            return {'state': 'none', 'message': ''}
        cached = self.cache.get((session, profile))
        if cached and cached[0] > time.monotonic():
            return cached[1]
        offered = json.loads(row['deliveries'])
        snapshot = self.status([slot['id'] for slot in offered], since=row['since'])
        result = outcome(snapshot, profile, row['email'], offered)
        self.cache[(session, profile)] = (time.monotonic() + STATUS_CACHE_SECONDS, result)
        if len(self.cache) > 5000:
            now = time.monotonic()
            self.cache = {key: value for key, value in self.cache.items() if value[0] > now}
        return result


def outcome(snapshot, profile, email, offered, now_ms=None):
    """The candidate-facing state from Daybreak's operations_status (its sign-in evidence since the delivery)."""
    now_ms = time.time() * 1000 if now_ms is None else now_ms
    mine = {slot['id'] for slot in offered}
    deliveries = [d for d in snapshot.get('deliveries') or [] if isinstance(d, dict) and d.get('id') in mine]
    received = [d for d in deliveries if d.get('receipt_at')]
    runs = sorted((r for r in snapshot.get('evidence') or [] if isinstance(r, dict) and r.get('profile_id') == profile
                   and r.get('kind') in ('connect', 'update')), key=lambda r: str(r.get('completed_at') or ''))
    last = runs[-1] if runs else None
    if last and last.get('same_account') and (last.get('state') == 'success' or (
            last.get('state') == 'skipped' and last.get('result_code') == 'unchanged')):
        return {'state': 'connected', 'message': 'Naukri login verified. Your account is connected to Daybreak.'}
    if last and last.get('state') == 'attention':
        state, message = OUTCOMES.get(last.get('result_code'), ('team', 'The ResumeOps team will finish connecting '
                                                                         'your Naukri account.'))
        return {'state': state, 'message': message}
    roster = {row.get('id'): row for row in snapshot.get('roster') or [] if isinstance(row, dict)}
    if profile not in roster or normalise_email(roster[profile].get('email')) != email:
        return {'state': 'team', 'message': 'The ResumeOps team will finish connecting your Naukri account.'}
    if len(received) < len(mine):
        if any(int(slot['expiresAt']) <= now_ms for slot in offered if slot['id'] not in
               {d.get('id') for d in received}):
            return {'state': 'expired', 'message': 'The Daybreak computers did not pick up your login in time. '
                                                   'Verify again.'}
        return {'state': 'delivering', 'message': 'Sent to Daybreak. Waiting for its computers…'}
    return {'state': 'signing_in', 'message': 'Signing in to Naukri (read-only)…'}


def main(argv):
    if len(argv) < 3:
        sys.exit(__doc__)
    root, command = Path(argv[1]), argv[2]
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from automation_jobs import AutomationJobs
    from resume_dashboard import Workspace
    bridge = DaybreakBridge(root, AutomationJobs(Workspace(root, code_root=Path(__file__).resolve().parents[1])).connection)
    if command == 'public-key':
        print(bridge.public_key())
    elif command == 'workers':
        approved = bridge.approvals()
        for worker in bridge.status().get('workers') or []:
            key = worker.get('publicKey')
            print(json.dumps({'name': worker.get('name'), 'workerId': worker.get('id'), 'keyId': worker.get('keyId'),
                              'enabled': worker.get('enabled'), 'recipient': worker.get('recipient'),
                              'fingerprint': worker_fingerprint(key) if key else None,
                              'problem': worker_key_problem(key) if key else 'no key',
                              'approved': worker.get('keyId') in approved}))
    elif command == 'approve' and len(argv) == 5:
        workers = {w.get('keyId'): w for w in bridge.status().get('workers') or []}
        worker = workers.get(argv[3])
        if not worker or not worker.get('publicKey'):
            sys.exit('Daybreak has no worker with that key id.')
        if worker_fingerprint(worker['publicKey']) != argv[4] or worker_key_problem(worker['publicKey']):
            sys.exit('The fingerprint does not match the key Daybreak offers. Nothing was approved.')
        bridge.approve(argv[3], argv[4], worker['id'], worker.get('name') or '')
        print(f"Approved {worker.get('name')}.")
    else:
        sys.exit(__doc__)


if __name__ == '__main__':
    main(sys.argv)
