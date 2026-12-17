"""Record sanitized Alertmanager notifications to stdout for laboratory evidence."""

import json
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
import re

NAMES = {"LogiAndesOrderBudgetFastBurn", "LogiAndesOrderBudgetSlowBurn"}
STATES = {"firing", "resolved"}
MAX_BODY = 65536


def notifications(payload):
    alerts = payload["alerts"]
    if not isinstance(alerts, list) or not alerts:
        raise ValueError("Missing alerts")
    records = []
    for alert in alerts:
        name = alert["labels"]["alertname"]
        status = alert["status"]
        if name not in NAMES or status not in STATES:
            raise ValueError("Unexpected alert")
        starts_at = alert["startsAt"]
        if not isinstance(starts_at, str) or not re.fullmatch(r"[0-9TZ:.+\-]{1,40}", starts_at):
            raise ValueError("Invalid timestamp")
        records.append({"alert": name, "status": status, "starts_at": starts_at,
                        "test": alert["labels"].get("test") == "smoke"})
    return records


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        self.send_response(200 if self.path == "/healthz" else 404)
        self.end_headers()

    def do_POST(self):
        if self.path != "/alerts":
            self.send_response(404)
            self.end_headers()
            return
        try:
            length = int(self.headers.get("Content-Length", 0))
            if not 0 < length <= MAX_BODY:
                raise ValueError("Body size")
            self.connection.settimeout(5)
            records = notifications(json.loads(self.rfile.read(length)))
        except (ValueError, KeyError, TypeError, OSError, RecursionError):
            self.send_response(400)
        else:
            for record in records:
                print(json.dumps({"received_at": datetime.now(timezone.utc).isoformat(), **record}), flush=True)
            self.send_response(204)
        self.end_headers()


if __name__ == "__main__":
    HTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
