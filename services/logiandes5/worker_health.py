"""Local readiness marker shared by the AMQP worker and its exec probe."""

import json
import logging
import os
from pathlib import Path
import tempfile
import time

LOG = logging.getLogger(__name__)
MAX_AGE_SECONDS = 60


def marker_path():
    return Path(tempfile.gettempdir()) / "logiandes-worker-ready.json"


def clear():
    try:
        marker_path().unlink(missing_ok=True)
    except OSError as error:
        LOG.warning("No se pudo borrar la marca AMQP (%s)", type(error).__name__)


def refresh():
    path = marker_path()
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=path.parent, delete=False,
        ) as stream:
            temporary = Path(stream.name)
            json.dump({"pid": os.getpid(), "monotonic": time.monotonic()}, stream)
        temporary.replace(path)
    except OSError as error:
        LOG.warning("No se pudo renovar la marca AMQP (%s)", type(error).__name__)
    finally:
        if temporary is not None:
            try:
                temporary.unlink(missing_ok=True)
            except OSError:
                LOG.warning("No se pudo borrar el archivo temporal de salud AMQP")


def is_ready(expected_pid=1):
    try:
        state = json.loads(marker_path().read_text(encoding="utf-8"))
        pid, stamp = state["pid"], state["monotonic"]
        if type(pid) is not int or pid != expected_pid or type(stamp) not in (int, float):
            return False
        return 0 <= time.monotonic() - stamp <= MAX_AGE_SECONDS
    except (OSError, ValueError, TypeError, KeyError, OverflowError, RecursionError):
        return False


if __name__ == "__main__":
    # El ENTRYPOINT exec del contenedor inicia el worker como PID 1.
    raise SystemExit(0 if is_ready() else 1)
