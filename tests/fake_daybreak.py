"""A stand-in for Daybreak's signed credentials intake (POST /api/credentials), for tests and the browser check.

It behaves like the real route in daybreak-naukri-morning-desk (route handler for /api/credentials, the Operations
branch): every request must carry a valid Ed25519 signature over "daybreak-operations-intake-v1", the method, the
path, the timestamp, the nonce and the body's SHA-256, from the one public key it was given. prepare creates or finds
the candidate and offers one delivery per worker; commit takes envelopes for exactly those deliveries; and
operations_status returns workers, the candidate list, the asked-for deliveries and sign-in evidence.

The workers are real RSA-3072 keys: commit opens every envelope the way a worker's openCredential does, so a test
proves the password the browser or bridge sealed is what a Daybreak computer would read. No Naukri request is made.
"""
import base64
import hashlib
import json
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

FIELDS = ('version', 'candidateId', 'workerId', 'enrollmentId', 'keyId', 'email', 'expiresAt')


def b64url(number):
    return base64.urlsafe_b64encode(number.to_bytes((number.bit_length() + 7) // 8, 'big')).decode().rstrip('=')


class Worker:
    def __init__(self, name):
        self.id, self.key_id, self.name = str(uuid.uuid4()), str(uuid.uuid4()), name
        self.private = rsa.generate_private_key(public_exponent=65537, key_size=3072)
        numbers = self.private.public_key().public_numbers()
        # The member order Daybreak stores (kty, n, e, alg, ext, key_ops); the fingerprint sorts them anyway.
        self.jwk = {'kty': 'RSA', 'n': b64url(numbers.n), 'e': 'AQAB', 'alg': 'RSA-OAEP-256', 'ext': True,
                    'key_ops': ['encrypt']}

    def open(self, envelope):
        """What the worker's openCredential reads from an envelope (raises when it is not authentic)."""
        meta = {key: envelope[key] for key in FIELDS}
        raw = self.private.decrypt(base64.b64decode(envelope['wrappedKey']), padding.OAEP(
            mgf=padding.MGF1(algorithm=hashes.SHA256()), algorithm=hashes.SHA256(), label=None))
        plain = AESGCM(raw).decrypt(base64.b64decode(envelope['iv']), base64.b64decode(envelope['ciphertext']),
                                    json.dumps(meta, separators=(',', ':')).encode())
        result = json.loads(plain)
        assert list(result) == ['password'], result
        return result['password']


class FakeDaybreak:
    def __init__(self, public_key_b64, workers=('RTX 4060', 'Jagadeesh')):
        self.verify_key = Ed25519PublicKey.from_public_bytes(base64.b64decode(public_key_b64))
        self.workers = [Worker(name) for name in workers]
        self.roster = {}       # id -> {id, name, email, enabled, consent_at, session_status}
        self.deliveries = {}   # id -> delivery row
        self.evidence = []
        self.opened = []       # (profile, worker name, password) from every committed envelope
        self.calls = []        # actions, in order
        self.lock = threading.Lock()
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                body = self.rfile.read(int(self.headers.get('Content-Length', '0')))
                status, result = fake.handle(self.path, self.headers, body)
                data = json.dumps(result).encode()
                self.send_response(status)
                self.send_header('Content-Type', 'application/json')
                self.send_header('Content-Length', str(len(data)))
                self.end_headers()
                self.wfile.write(data)

        self.server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        self.url = f'http://127.0.0.1:{self.server.server_port}'
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()

    # The route -------------------------------------------------------------------------------------------------

    def handle(self, path, headers, body):
        timestamp, nonce = headers.get('X-Operations-Timestamp', ''), headers.get('X-Operations-Nonce', '')
        message = '\n'.join(['daybreak-operations-intake-v1', 'POST', path, timestamp, nonce,
                             hashlib.sha256(body).hexdigest()]).encode()
        try:
            assert path == '/api/credentials' and len(timestamp) == 13 and len(nonce) == 32
            assert abs(time.time() * 1000 - int(timestamp)) <= 120000
            self.verify_key.verify(base64.b64decode(headers.get('X-Operations-Signature', '')), message)
        except Exception:  # noqa: BLE001 - any failure is the same refusal, as in Daybreak
            return 403, {'error': 'Operations authorization failed.'}
        request = json.loads(body)
        action = request.get('action')
        with self.lock:
            self.calls.append(action)
            if action == 'operations_status':
                return 200, self.status(request)
            if action == 'prepare':
                return self.prepare(request)
            if action == 'commit':
                return self.commit(request)
        return 400, {'error': 'Unknown credential action.'}

    def status(self, request):
        since = request.get('since')
        wanted = set(request.get('deliveryIds') or [])
        return {
            'workers': [{'id': w.id, 'name': w.name, 'keyId': w.key_id, 'publicKey': w.jwk, 'enabled': True,
                         'recipient': True, 'priority': n} for n, w in enumerate(self.workers)],
            'roster': list(self.roster.values()),
            'deliveries': [{key: d[key] for key in ('id', 'profile_id', 'worker_id', 'key_id', 'kind', 'expires_at',
                                                     'receipt_at', 'created_at', 'committed')}
                           for d in self.deliveries.values() if d['id'] in wanted],
            'evidence': [run for run in self.evidence if since is None or run['created_ms'] >= since],
            'serverTime': int(time.time() * 1000)}

    def prepare(self, request):
        email = request['email'].strip().lower()
        if request.get('id'):
            profile = self.roster.get(request['id'])
            if not profile or profile['email'] != email:
                return 409, {'error': 'Candidate account does not match.'}
            disposition = 'updated'
        else:
            profile = next((p for p in self.roster.values() if p['email'] == email), None)
            disposition = 'updated'
            if profile is None:
                disposition = 'imported'
                if request.get('create') is not True:
                    return 404, {'error': 'Candidate is not in Daybreak.'}
                profile = {'id': str(uuid.uuid4()), 'name': request['name'], 'email': email, 'enabled': 1,
                           'consent_at': time.strftime('%Y-%m-%dT%H:%M:%SZ'), 'session_status': 'disconnected'}
                self.roster[profile['id']] = profile
        expires = int(time.time() * 1000) + 15 * 60 * 1000
        offered = []
        for worker in self.workers:
            slot = {'id': str(uuid.uuid4()), 'workerId': worker.id, 'keyId': worker.key_id, 'publicKey': worker.jwk,
                    'email': email, 'candidateId': profile['id'], 'expiresAt': expires}
            self.deliveries[slot['id']] = {'id': slot['id'], 'profile_id': profile['id'], 'worker_id': worker.id,
                                           'key_id': worker.key_id, 'kind': 'candidate', 'expires_at': expires,
                                           'receipt_at': None, 'created_at': int(time.time() * 1000),
                                           'committed': 0, 'email': email}
            offered.append(slot)
        return 200, {'candidate': {'id': profile['id'], 'name': profile['name'], 'email': email},
                     'disposition': disposition, 'deliveries': offered}

    def commit(self, request):
        envelopes = request.get('envelopes') or []
        if len(envelopes) != len(self.workers) or {e['workerId'] for e in envelopes} != {w.id for w in self.workers}:
            return 400, {'error': 'Envelopes must match every configured worker and one candidate.'}
        for envelope in envelopes:
            delivery = self.deliveries.get(envelope['enrollmentId'])
            if not delivery or delivery['committed'] or delivery['expires_at'] != envelope['expiresAt'] \
                    or delivery['profile_id'] != envelope['candidateId'] or delivery['email'] != envelope['email']:
                return 409, {'error': 'Credential enrollment expired or changed.'}
        for envelope in envelopes:
            worker = next(w for w in self.workers if w.id == envelope['workerId'])
            self.opened.append((envelope['candidateId'], worker.name, worker.open(envelope)))
            self.deliveries[envelope['enrollmentId']]['committed'] = 1
        return 200, {'accepted': True, 'candidateId': envelopes[0]['candidateId'], 'status': 'awaiting_worker_receipts'}

    # What Daybreak's computers then do -----------------------------------------------------------------------------

    def collect(self, profile):
        """Every worker collects its envelope (a receipt)."""
        with self.lock:
            for delivery in self.deliveries.values():
                if delivery['profile_id'] == profile and delivery['committed']:
                    delivery['receipt_at'] = int(time.time() * 1000)

    def sign_in(self, profile, state='success', code='connected'):
        """The automatic read-only connect finished with this outcome."""
        with self.lock:
            now = int(time.time() * 1000)
            self.evidence.append({'profile_id': profile, 'kind': 'connect', 'state': state, 'result_code': code,
                                  'runner_worker': self.workers[0].id, 'completed_at': time.strftime('%Y-%m-%dT%H:%M:%SZ'),
                                  'same_account': 1, 'created_ms': now})
            if state == 'success':
                self.roster[profile]['session_status'] = 'connected'
