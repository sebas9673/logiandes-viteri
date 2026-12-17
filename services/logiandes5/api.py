"""HTTP interfaces and authenticated order submission in Kubernetes."""

import json
import logging
import os
import threading
import time
from decimal import Decimal, DecimalException
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

import jwt
import psycopg2
from jwt.exceptions import PyJWTError
from opentelemetry.trace import SpanKind, StatusCode
from prometheus_client import CONTENT_TYPE_LATEST, CollectorRegistry, Counter, Histogram, generate_latest
from psycopg2.pool import PoolError

from .producer import persist_order
from .telemetry import extract_context, span

ISSUER = "http://192.168.204.22:30880/realms/logiandes"
AUDIENCE = "logi-api"
JWKS_URL = os.getenv(
    "OIDC_JWKS_URL",
    f"{ISSUER}/protocol/openid-connect/certs",
)
DEMO_ROLES = frozenset({"cliente-corporativo", "despachador", "auditor"})
ORDER_ROLES = frozenset({"cliente-corporativo"})
ORDERS_PATH = "/api/pedidos"
MAX_BODY_BYTES = 4096
LOG = logging.getLogger(__name__)


def make_handler(role, jwks_client, *, order_writer=persist_order):
    status_path = f"/api/{role}/status"
    protected_path = f"/api/{role}/protected"
    routes = {"/healthz", status_path, protected_path}
    if role == "saga":
        routes.add(ORDERS_PATH)
    registry = CollectorRegistry()
    labels = ("method", "route", "status")
    requests = Counter("logiandes_http_requests_total", "HTTP requests", labels, registry=registry)
    errors = Counter("logiandes_http_errors_total", "HTTP 4xx and 5xx responses", labels, registry=registry)
    duration = Histogram("logiandes_http_request_duration_seconds", "HTTP response duration", labels, registry=registry)
    if role == "saga":
        requests.labels("POST", ORDERS_PATH, "201")

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.observe(self.get)

        def do_POST(self):
            self.observe(self.traced_post)

        def traced_post(self, path):
            if role != "saga" or path != ORDERS_PATH:
                self.post(path)
                return
            with span(
                "POST /api/pedidos", context=extract_context(self.headers), kind=SpanKind.SERVER,
                attributes={"http.request.method": "POST", "http.route": ORDERS_PATH},
            ) as request_span:
                self.post(path)
                if self.response_status is not None:
                    request_span.set_attribute("http.response.status_code", int(self.response_status))
                    if self.response_status >= 500:
                        request_span.set_status(StatusCode.ERROR)

        def log_request(self, code="-", size="-"):
            LOG.info("Solicitud HTTP %s", code)

        def log_error(self, format, *args):
            LOG.warning("Error de protocolo HTTP")

        def observe(self, handler):
            try:
                path = urlsplit(self.path).path
            except ValueError:
                path = ""
            if self.command == "GET" and path == "/metrics":
                self.send_body(HTTPStatus.OK, generate_latest(registry), CONTENT_TYPE_LATEST)
                return
            if getattr(self.server, "metrics_only", False):
                self.send_json(HTTPStatus.NOT_FOUND, {"error": "not_found"})
                return
            start = time.monotonic()
            self.response_status = None
            try:
                handler(path)
            finally:
                if self.response_status is not None:
                    values = (self.command, path if path in routes else "unmatched", str(self.response_status))
                    requests.labels(*values).inc()
                    duration.labels(*values).observe(time.monotonic() - start)
                    if self.response_status >= 400:
                        errors.labels(*values).inc()

        def send_response(self, code, message=None):
            self.response_status = code
            super().send_response(code, message)

        def get(self, path):
            if path == "/healthz":
                self.send_json(HTTPStatus.OK, {"status": "ok"})
            elif path == status_path:
                self.send_json(HTTPStatus.OK, {"service": role, "status": "ok", "mode": "http-only"})
            elif path == protected_path:
                if self.authorize(DEMO_ROLES):
                    self.send_json(HTTPStatus.OK, {"service": role, "status": "ok"})
            else:
                self.send_json(HTTPStatus.NOT_FOUND, {"error": "not_found"})

        def post(self, path):
            if role != "saga" or path != ORDERS_PATH:
                self.send_json(HTTPStatus.NOT_FOUND, {"error": "not_found"})
                return
            if not self.authorize(ORDER_ROLES):
                return
            if self.headers.get_content_type() != "application/json":
                self.send_json(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, {"error": "expected_json"})
                return
            lengths = self.headers.get_all("Content-Length", [])
            if (
                self.headers.get_all("Transfer-Encoding")
                or len(lengths) != 1
                or not lengths[0].isascii()
                or not lengths[0].isdigit()
            ):
                self.send_json(HTTPStatus.BAD_REQUEST, {"error": "invalid_content_length"})
                return
            if len(lengths[0]) > 10 or int(lengths[0]) > MAX_BODY_BYTES:
                self.send_json(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, {"error": "body_too_large"})
                return
            length = int(lengths[0])
            self.connection.settimeout(5)
            try:
                body = self.rfile.read(length)
                if len(body) != length:
                    raise ValueError("Incomplete body")
                payload = json.loads(body.decode("utf-8"), parse_int=Decimal, parse_float=Decimal)
                if not isinstance(payload, dict) or payload.keys() != {"cliente", "importe"}:
                    raise ValueError("Expected cliente and importe")
                cliente, importe = payload["cliente"], payload["importe"]
                if not isinstance(cliente, str) or not 1 <= len(cliente.strip()) <= 120 or any(
                    ord(c) < 32 for c in cliente
                ):
                    raise ValueError("Invalid cliente")
                cliente.encode("utf-8")
                if not isinstance(importe, Decimal) or not importe.is_finite() or not (
                    0 < importe <= Decimal("9999999999.99") and importe.as_tuple().exponent >= -2
                ):
                    raise ValueError("Invalid importe")
            except TimeoutError:
                self.send_json(HTTPStatus.REQUEST_TIMEOUT, {"error": "request_timeout"})
                return
            except (ValueError, DecimalException, RecursionError):
                self.send_json(HTTPStatus.BAD_REQUEST, {"error": "invalid_order"})
                return

            try:
                order_id = order_writer(cliente.strip(), importe)
            except (psycopg2.OperationalError, psycopg2.InterfaceError, PoolError) as error:
                LOG.error("Order storage unavailable (%s)", type(error).__name__)
                self.send_json(HTTPStatus.SERVICE_UNAVAILABLE, {"error": "storage_unavailable"})
                return
            except Exception as error:
                LOG.error("Order creation failed (%s)", type(error).__name__)
                self.send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": "order_creation_failed"})
                return
            self.send_json(HTTPStatus.CREATED, {"pedido_id": order_id})

        def authorize(self, allowed_roles):
            authorization = self.headers.get_all("Authorization", [])
            parts = authorization[0].split() if len(authorization) == 1 else []
            if len(parts) != 2 or parts[0].lower() != "bearer":
                self.send_json(HTTPStatus.UNAUTHORIZED, {"error": "unauthorized"}, challenge="Bearer")
                return False

            token = parts[1]
            try:
                header = jwt.get_unverified_header(token)
                if header.get("alg") != "RS256" or not isinstance(header.get("kid"), str) or not header["kid"]:
                    raise jwt.InvalidTokenError("Unexpected JWT header")
                key = jwks_client.get_signing_key(header["kid"])
                claims = jwt.decode(
                    token, key, algorithms=["RS256"], issuer=ISSUER, audience=AUDIENCE,
                    options={"require": ["exp", "iss", "aud"], "verify_nbf": True},
                )
            except (PyJWTError, ValueError):
                self.send_json(
                    HTTPStatus.UNAUTHORIZED, {"error": "unauthorized"}, challenge='Bearer error="invalid_token"'
                )
                return False

            realm_access = claims.get("realm_access")
            roles = realm_access.get("roles") if isinstance(realm_access, dict) else None
            if not isinstance(roles, list) or not any(
                isinstance(value, str) and value in allowed_roles for value in roles
            ):
                self.send_json(HTTPStatus.FORBIDDEN, {"error": "forbidden"})
                return False
            return True

        def send_json(self, status, payload, *, challenge=None):
            body = json.dumps(payload).encode("utf-8")
            self.send_body(status, body, "application/json; charset=utf-8", challenge=challenge)

        def send_body(self, status, body, content_type, *, challenge=None):
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            if challenge:
                self.send_header("WWW-Authenticate", challenge)
            self.end_headers()
            self.wfile.write(body)

    return Handler


def serve():
    role = os.environ.get("SERVICE_ROLE", "").strip()
    if not role:
        raise SystemExit("SERVICE_ROLE es obligatorio para iniciar la API")

    jwks_client = jwt.PyJWKClient(JWKS_URL, timeout=3)
    handler = make_handler(role, jwks_client)
    metrics_port = os.getenv("METRICS_PORT")
    if metrics_port:
        with ThreadingHTTPServer(("0.0.0.0", int(metrics_port)), handler) as metrics:
            metrics.metrics_only = True
            thread = threading.Thread(target=metrics.serve_forever)
            thread.start()
            try:
                serve_http(handler)
            finally:
                metrics.shutdown()
                thread.join()
    else:
        serve_http(handler)


def serve_http(handler):
    with ThreadingHTTPServer(("0.0.0.0", 8080), handler) as server:
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
