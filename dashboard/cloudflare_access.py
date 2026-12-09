"""Verify Cloudflare Access user tokens for an explicitly configured public origin."""

# Seconds of clock difference tolerated between Cloudflare, which issues a token, and this laptop, which checks it at
# once. On 10 Dec 2026 the laptop ran 0.8-2 s behind Cloudflare, so the token from a fresh sign-in was "not yet valid"
# (its iat lay in the laptop's future): the dashboard answered "access denied" right after every sign-in, and the page
# asked to sign in again. A minute covers any ordinary drift; revocation and expiry are still enforced by Cloudflare at
# its edge, before a request reaches the laptop.
LEEWAY = 60


class AccessVerifier:
    def __init__(self, team, audience, keys=None):
        import jwt

        self.jwt = jwt
        self.issuer = f'https://{team}.cloudflareaccess.com'
        self.audience = audience
        self.keys = keys or jwt.PyJWKClient(f'{self.issuer}/cdn-cgi/access/certs', timeout=5)
        self.known = {}  # key id -> public key, as Cloudflare last served it

    def accepts(self, token):
        return self.claims(token) is not None

    def signing_key(self, token):
        """The public key that signed ``token``. When Cloudflare's key set cannot be downloaded (the client refreshes
        it every few minutes), a key it served before is used, so a network blip does not refuse every signed-in
        request; an unknown key is still refused."""
        try:
            found = self.keys.get_signing_key_from_jwt(token)
        except self.jwt.PyJWKClientConnectionError:
            key = self.known.get(self.jwt.get_unverified_header(token).get('kid'))
            if key is None:
                raise
            return key
        if getattr(found, 'key_id', None):
            self.known[found.key_id] = found.key
        return found.key

    def claims(self, token):
        """Verified claims of a Cloudflare Access application token, or None."""
        if not token or len(token) > 8192:
            return None
        try:
            claims = self.jwt.decode(
                token, self.signing_key(token), algorithms=['RS256'], audience=self.audience, issuer=self.issuer,
                leeway=LEEWAY, options={'require': ['exp', 'iat', 'iss', 'aud', 'email']},
            )
        except self.jwt.PyJWTError:
            return None
        return claims if claims.get('email') else None
