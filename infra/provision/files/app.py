"""Serve a fixed application identity and a readiness response."""

import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Application(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path not in ("/", "/healthz"):
            self.send_error(404)
            return
        body = f"{self.server.identity}\n".encode("ascii")
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=ascii")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    address, identity = sys.argv[1:]
    with ThreadingHTTPServer((address, 8080), Application) as server:
        server.identity = identity
        server.serve_forever()
