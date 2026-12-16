"""Offline test of signed Cloudflare Access token checks."""
import time
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa

from cloudflare_access import LEEWAY, AccessVerifier


class AccessTest(unittest.TestCase):
    def test_signature_audience_and_expiration(self):
        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        now = int(time.time())
        verifier = AccessVerifier('team-example', 'dashboard-audience')
        base = {'iss': verifier.issuer, 'aud': [verifier.audience], 'iat': now,
                'exp': now + 120, 'email': 'owner@example.com'}
        with patch.object(verifier.keys, 'get_signing_key_from_jwt',
                          return_value=SimpleNamespace(key=key.public_key())):
            for updates, expected in (({}, True), ({'aud': ['wrong']}, False),
                                      ({'exp': now - LEEWAY - 60}, False), ({'email': ''}, False),
                                      ({'iss': 'https://wrong.example'}, False),
                                      # 10 Dec 2026: the laptop's clock ran up to 2 s behind Cloudflare's, so the token
                                      # of a fresh sign-in was refused as "not yet valid" and the page asked to sign in
                                      # again. A small difference is tolerated; a token from the far future is not.
                                      ({'iat': now + 2}, True), ({'iat': now + 30}, True),
                                      ({'iat': now + 600}, False)):
                with self.subTest(updates=updates):
                    token = jwt.encode({**base, **updates}, key, algorithm='RS256')
                    self.assertIs(verifier.accepts(token), expected)
            untrusted_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
            self.assertFalse(verifier.accepts(jwt.encode(base, untrusted_key, algorithm='RS256')))
            self.assertFalse(verifier.accepts(None))

    def test_a_failed_key_download_keeps_the_keys_cloudflare_served_before(self):
        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        other = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        now = int(time.time())

        class Keys:
            """Cloudflare's key set: served once, then unreachable (a network blip at a refresh)."""
            online = True

            def get_signing_key_from_jwt(self, token):
                if not self.online:
                    raise jwt.PyJWKClientConnectionError('Fail to fetch data from the url, err: timed out')
                return SimpleNamespace(key=key.public_key(), key_id='k1')

        keys = Keys()
        verifier = AccessVerifier('team-example', 'dashboard-audience', keys=keys)
        claims = {'iss': verifier.issuer, 'aud': [verifier.audience], 'iat': now, 'exp': now + 120,
                  'email': 'owner@example.com'}
        token = jwt.encode(claims, key, algorithm='RS256', headers={'kid': 'k1'})
        self.assertTrue(verifier.accepts(token))
        keys.online = False
        self.assertTrue(verifier.accepts(token), 'a signed-in request is not refused while the key set is unreachable')
        # Only a key Cloudflare served is trusted: another key id, or a forged signature under the known id, is refused.
        self.assertFalse(verifier.accepts(jwt.encode(claims, other, algorithm='RS256', headers={'kid': 'k2'})))
        self.assertFalse(verifier.accepts(jwt.encode(claims, other, algorithm='RS256', headers={'kid': 'k1'})))
        # Never fetched: nothing to fall back on.
        fresh = AccessVerifier('team-example', 'dashboard-audience', keys=keys)
        self.assertFalse(fresh.accepts(token))


if __name__ == '__main__':
    unittest.main()
