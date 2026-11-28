"""Record HTTP requests or UTC event markers without controlling any VM."""

import argparse
import csv
import math
import re
import sys
import time
from datetime import datetime, timezone
from http.client import HTTPException
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, ProxyHandler, build_opener


class DirectProbe(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


OPENER = build_opener(ProxyHandler({}), DirectProbe())
APP_MARKER = re.compile(rb"\bAPP ([AB])\b")


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def probe(url, timeout):
    try:
        with OPENER.open(url, timeout=timeout) as response:
            identities = set(APP_MARKER.findall(response.read(4096)))
            backend = "APP_" + identities.pop().decode("ascii") if len(identities) == 1 else "NONE"
            return str(response.status), backend
    except HTTPError as error:
        with error:
            return str(error.code), "NONE"
    except (URLError, OSError, HTTPException):
        return "000", "NONE"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    monitor = commands.add_parser("monitor")
    monitor.add_argument("url")
    monitor.add_argument("--seconds", type=int, default=360)
    monitor.add_argument("--interval", type=float, default=1)
    monitor.add_argument("--timeout", type=float, default=3)
    marker = commands.add_parser("mark")
    marker.add_argument("event", nargs="?")
    args = parser.parse_args()
    writer = csv.writer(sys.stdout, lineterminator="\n")
    if args.command == "mark":
        if args.event is None:
            writer.writerow(("timestamp_utc", "event"))
        else:
            writer.writerow((utc_now(), args.event))
        return
    if not all(math.isfinite(value) and value > 0 for value in (args.seconds, args.interval, args.timeout)):
        parser.error("La duración, el intervalo y el timeout deben ser finitos y positivos.")

    writer.writerow(("request_start_utc", "response_end_utc", "http_code", "backend", "elapsed_s"))
    started = time.monotonic()
    deadline = started + args.seconds
    while started < deadline:
        request_start = utc_now()
        code, backend = probe(args.url, args.timeout)
        writer.writerow((request_start, utc_now(), code, backend, f"{time.monotonic() - started:.3f}"))
        sys.stdout.flush()
        time.sleep(max(0, min(started + args.interval, deadline) - time.monotonic()))
        started = time.monotonic()


if __name__ == "__main__":
    main()
