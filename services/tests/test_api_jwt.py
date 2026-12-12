import json
import os
import subprocess
import sys
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa

from logiandes5.api import AUDIENCE, DEMO_ROLES, ISSUER, make_handler


class JwksConfigurationTests(unittest.TestCase):
    def test_environment_overrides_jwks_url_and_preserves_issuer(self):
        internal_url = (
            "http://keycloak.logi-auth.svc.cluster.local:8080"
            "/realms/logiandes/protocol/openid-connect/certs"
        )
        result = subprocess.check_output(
            [sys.executable, "-c", "from logiandes5.api import JWKS_URL, ISSUER; print(JWKS_URL, ISSUER)"],
            env={**os.environ, "OIDC_JWKS_URL": internal_url},
            text=True,
        )
        self.assertEqual(
            result.strip(),
            f"{internal_url} http://192.168.204.22:30880/realms/logiandes",
        )


class JwtApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        cls.other_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        public_jwk = jwt.algorithms.RSAAlgorithm.to_jwk(cls.key.public_key(), as_dict=True)
        public_jwk.update(kid="test", alg="RS256", use="sig")
        jwks = json.dumps({"keys": [public_jwk]}).encode()

        class JwksHandler(BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path != "/certs":
                    self.send_error(404)
                    return
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(jwks)

            def log_message(self, *args):
                pass

        jwks_url = cls.start_server(JwksHandler) + "/certs"
        cls.api = cls.start_server(make_handler("saga", jwt.PyJWKClient(jwks_url, timeout=2)))

    @classmethod
    def start_server(cls, handler):
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        cls.addClassCleanup(server.server_close)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        cls.addClassCleanup(thread.join)
        cls.addClassCleanup(server.shutdown)
        return f"http://127.0.0.1:{server.server_port}"

    def token(self, *, key=None, kid="test", omit=(), **overrides):
        claims = {
            "iss": ISSUER, "aud": [AUDIENCE, "account"], "exp": int(time.time()) + 60,
            "realm_access": {"roles": ["auditor"]},
        }
        claims.update(overrides)
        for name in omit:
            del claims[name]
        return jwt.encode(claims, key or self.key, algorithm="RS256", headers={"kid": kid})

    def get(self, path, authorization=None):
        headers = {"Authorization": authorization} if authorization else {}
        request = Request(self.api + path, headers=headers)
        try:
            response = urlopen(request, timeout=5)
        except HTTPError as error:
            response = error
        with response:
            return response.code, response.headers, json.load(response)

    def protected(self, token):
        return self.get("/api/saga/protected", f"Bearer {token}")

    def test_public_paths_remain_available(self):
        self.assertEqual(self.get("/healthz")[0], 200)
        self.assertEqual(self.get("/api/saga/status")[0], 200)
        self.assertEqual(self.get("/api/credito/protected")[0], 404)

    def test_missing_and_malformed_credentials(self):
        for header in (None, "Basic token", "Bearer not-a-jwt", "Bearer a b"):
            with self.subTest(header=header):
                status, headers, _ = self.get("/api/saga/protected", header)
                self.assertEqual(status, 401)
                self.assertTrue(headers["WWW-Authenticate"].startswith("Bearer"))

    def test_allowed_realm_roles(self):
        for role in DEMO_ROLES:
            with self.subTest(role=role):
                self.assertEqual(self.protected(self.token(realm_access={"roles": [role]}))[0], 200)

    def test_wrong_roles_and_malformed_role_claims(self):
        for access in (None, {"roles": ["administrador"]}, {"roles": "auditor"}, {"roles": [None, {}]}):
            with self.subTest(access=access):
                self.assertEqual(self.protected(self.token(realm_access=access))[0], 403)

    def test_temporal_claims_issuer_and_audience(self):
        now = int(time.time())
        for claims in (
            {"exp": now - 1}, {"exp": None}, {"nbf": now + 60}, {"nbf": []},
            {"iss": "https://otro.example/realms/logiandes"},
            {"aud": ["account"]}, {"aud": None},
        ):
            with self.subTest(claims=claims):
                self.assertEqual(self.protected(self.token(**claims))[0], 401)
        for name in ("exp", "iss", "aud"):
            with self.subTest(missing=name):
                self.assertEqual(self.protected(self.token(omit=(name,)))[0], 401)
        self.assertEqual(self.protected(self.token(nbf=now - 1, aud=AUDIENCE))[0], 200)

    def test_signature_key_id_and_algorithm(self):
        for token in (
            self.token(key=self.other_key),
            self.token(kid="unknown"),
            jwt.encode({"iss": ISSUER}, "x" * 32, algorithm="HS256", headers={"kid": "test"}),
        ):
            self.assertEqual(self.protected(token)[0], 401)
