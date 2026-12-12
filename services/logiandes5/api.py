"""HTTP interface for the Kubernetes phase without worker connections."""

import json
import os
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

import jwt
from jwt.exceptions import PyJWTError

ISSUER = "http://192.168.204.22:30880/realms/logiandes"
AUDIENCE = "logi-api"
JWKS_URL = os.getenv(
    "OIDC_JWKS_URL",
    f"{ISSUER}/protocol/openid-connect/certs",
)
DEMO_ROLES = frozenset({"cliente-corporativo", "despachador", "auditor"})


def make_handler(role, jwks_client):
    status_path = f"/api/{role}/status"
    protected_path = f"/api/{role}/protected"

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            path = urlsplit(self.path).path
            if path == "/healthz":
                self.send_json(HTTPStatus.OK, {"status": "ok"})
            elif path == status_path:
                self.send_json(HTTPStatus.OK, {"service": role, "status": "ok", "mode": "http-only"})
            elif path == protected_path:
                self.protected_status()
            else:
                self.send_json(HTTPStatus.NOT_FOUND, {"error": "not_found"})

        def protected_status(self):
            authorization = self.headers.get_all("Authorization", [])
            parts = authorization[0].split() if len(authorization) == 1 else []
            if len(parts) != 2 or parts[0].lower() != "bearer":
                self.send_json(HTTPStatus.UNAUTHORIZED, {"error": "unauthorized"}, challenge="Bearer")
                return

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
                return

            realm_access = claims.get("realm_access")
            roles = realm_access.get("roles") if isinstance(realm_access, dict) else None
            if not isinstance(roles, list) or not any(
                isinstance(value, str) and value in DEMO_ROLES for value in roles
            ):
                self.send_json(HTTPStatus.FORBIDDEN, {"error": "forbidden"})
                return
            self.send_json(HTTPStatus.OK, {"service": role, "status": "ok"})

        def send_json(self, status, payload, *, challenge=None):
            body = json.dumps(payload).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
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
    with ThreadingHTTPServer(("0.0.0.0", 8080), make_handler(role, jwks_client)) as server:
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
