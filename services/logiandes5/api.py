"""HTTP interface for the Kubernetes phase without worker connections."""

import json
import os
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit


def serve():
    role = os.environ.get("SERVICE_ROLE", "").strip()
    if not role:
        raise SystemExit("SERVICE_ROLE es obligatorio para iniciar la API")

    status_path = f"/api/{role}/status"

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            path = urlsplit(self.path).path
            if path == "/healthz":
                self.send_json(HTTPStatus.OK, {"status": "ok"})
            elif path == status_path:
                self.send_json(HTTPStatus.OK, {"service": role, "status": "ok", "mode": "http-only"})
            else:
                self.send_json(HTTPStatus.NOT_FOUND, {"error": "not_found"})

        def send_json(self, status, payload):
            body = json.dumps(payload).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    with ThreadingHTTPServer(("0.0.0.0", 8080), Handler) as server:
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
