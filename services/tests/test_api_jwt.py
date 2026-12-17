import json
import os
import subprocess
import sys
import threading
import time
import unittest
from decimal import Decimal
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from unittest.mock import Mock, patch

import jwt
import psycopg2
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from cryptography.hazmat.primitives.asymmetric import rsa

from logiandes5.api import AUDIENCE, DEMO_ROLES, ISSUER, make_handler
from logiandes5.producer import persist_order
from logiandes5 import telemetry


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
        cls.order_writer = Mock()
        handler = make_handler(
            "saga", jwt.PyJWKClient(jwks_url, timeout=2), order_writer=cls.order_writer,
        )
        cls.api = cls.start_server(handler)
        cls.metrics = cls.start_server(handler, metrics_only=True)

    def setUp(self):
        self.order_writer.reset_mock(return_value=True, side_effect=True)

    @classmethod
    def start_server(cls, handler, *, metrics_only=False):
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        server.metrics_only = metrics_only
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

    def post_order(self, token, body=b'{"cliente":"Logiandes","importe":10.50}', content_type="application/json",
                   *, traceparent=None):
        headers = {"Content-Type": content_type}
        if traceparent is not None:
            headers["traceparent"] = traceparent
        if token is not None:
            headers["Authorization"] = f"Bearer {token}"
        request = Request(self.api + "/api/pedidos", headers=headers, data=body)
        try:
            response = urlopen(request, timeout=5)
        except HTTPError as error:
            response = error
        with response:
            return response.code, json.load(response)

    def customer_token(self):
        return self.token(realm_access={"roles": ["cliente-corporativo"]})

    def test_order_trace_covers_authentication_and_preserves_parent(self):
        provider = TracerProvider()
        self.addCleanup(provider.shutdown)
        exporter = InMemorySpanExporter()
        provider.add_span_processor(SimpleSpanProcessor(exporter))
        parent = "00-0123456789abcdef0123456789abcdef-1234567890abcdef-01"
        self.order_writer.return_value = 42
        with patch.object(telemetry, "TRACER", provider.get_tracer(__name__)):
            self.assertEqual(self.post_order(None, traceparent=parent)[0], 401)
            self.order_writer.assert_not_called()
            self.assertEqual(self.post_order(self.customer_token(), traceparent=parent)[0], 201)
        spans = exporter.get_finished_spans()
        self.assertEqual([s.attributes["http.response.status_code"] for s in spans], [401, 201])
        self.assertTrue(all(s.parent.span_id == int("1234567890abcdef", 16) for s in spans))

    def test_order_requires_authenticated_customer(self):
        for token, expected in ((None, 401), ("invalid", 401), (self.token(), 403),
                                (self.token(realm_access={"roles": ["despachador"]}), 403)):
            with self.subTest(expected=expected):
                self.assertEqual(self.post_order(token)[0], expected)
        self.order_writer.assert_not_called()

    def test_order_validates_content(self):
        token = self.customer_token()
        for body in (b'{', b'[]', b'{"cliente":" ","importe":1}',
                     b'{"cliente":"a","importe":true}', b'{"cliente":"a","importe":NaN}',
                     b'{"cliente":"a","importe":-1}', b'{"cliente":"a","importe":1.001}',
                     b'{"cliente":"a","importe":10000000000}', b'{"cliente":"a","importe":"1"}'):
            with self.subTest(body=body):
                self.assertEqual(self.post_order(token, body)[0], 400)
        self.assertEqual(self.post_order(token, b" " * 4097)[0], 413)
        self.assertEqual(self.post_order(token, content_type="text/plain")[0], 415)
        self.order_writer.assert_not_called()

    def test_order_returns_persisted_id_and_metrics(self):
        self.order_writer.return_value = 42
        self.assertEqual(self.post_order(self.customer_token()), (201, {"pedido_id": 42}))
        self.order_writer.assert_called_once_with("Logiandes", Decimal("10.50"))
        self.assertEqual(self.post_order(None)[0], 401)
        self.assertEqual(self.get("/no-existe/42")[0], 404)
        with urlopen(self.metrics + "/metrics", timeout=5) as response:
            metrics = response.read().decode()
        self.assertIn('logiandes_http_requests_total{method="POST",route="/api/pedidos",status="201"}', metrics)
        self.assertIn('logiandes_http_errors_total{method="POST",route="/api/pedidos",status="401"}', metrics)
        self.assertIn('logiandes_http_request_duration_seconds_count{method="POST",route="/api/pedidos",status="201"}', metrics)
        self.assertIn('route="unmatched"', metrics)
        self.assertNotIn("/no-existe/42", metrics)
        with self.assertRaises(HTTPError) as error:
            urlopen(Request(self.metrics + "/api/pedidos", data=b"{}"), timeout=5)
        self.assertEqual(error.exception.code, 404)

    def test_order_errors_do_not_report_success(self):
        token = self.customer_token()
        self.order_writer.side_effect = psycopg2.OperationalError("simulated")
        self.assertEqual(self.post_order(token), (503, {"error": "storage_unavailable"}))
        self.order_writer.side_effect = RuntimeError("simulated")
        self.assertEqual(self.post_order(token), (500, {"error": "order_creation_failed"}))

    def test_persistence_uses_one_transaction_for_order_saga_and_outbox(self):
        with patch("logiandes5.producer.transaction") as transaction:
            cursor = transaction.return_value.__enter__.return_value
            cursor.fetchone.return_value = (42,)
            self.assertEqual(persist_order("Logiandes", Decimal("10.50")), 42)
        transaction.assert_called_once_with()
        queries = cursor.execute.call_args_list
        self.assertEqual(len(queries), 3)
        self.assertIn("INSERT INTO logi_t5.pedidos", queries[0].args[0])
        self.assertIn("INSERT INTO logi_t5.sagas", queries[1].args[0])
        self.assertEqual(queries[1].args[1], (42,))
        self.assertIn("INSERT INTO logi_t5.outbox", queries[2].args[0])
        self.assertEqual(queries[2].args[1][1:4], (42, "logiandes.eventos", "pedido.creado"))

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
