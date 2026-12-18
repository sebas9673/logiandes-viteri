import contextlib
import json
import logging
import os
import re
import ssl
import threading
import time
import uuid
from datetime import datetime

import pika
import psycopg2
from psycopg2.pool import ThreadedConnectionPool
from psycopg2.extensions import cursor
from opentelemetry.trace import SpanKind

from .telemetry import outbox_body, span, trace_headers

LOG = logging.getLogger("logiandes5")
_POOL = None
_POOL_LOCK = threading.Lock()
_QUERY_PREFIX = re.compile(
    r"^\s*(?:(SELECT)\b[^;]*?\bFROM|(INSERT)\s+INTO|(UPDATE))\s+logi_t5\.(\w+)",
    re.IGNORECASE,
)
_QUERY_TABLES = {
    "pedidos", "sagas", "outbox", "mensajes_procesados", "saga_transiciones",
    "reservas_cupo", "asignaciones", "rastreo_eventos", "facturas", "notificaciones",
}


def query_label(query):
    if isinstance(query, bytes):
        prefix = query[:256].decode("ascii", errors="ignore")
    elif isinstance(query, str):
        prefix = query[:256]
    else:
        return None
    match = _QUERY_PREFIX.match(prefix)
    if not match or match[4].lower() not in _QUERY_TABLES:
        return None
    operation = next(value for value in match.groups()[:3] if value)
    return f"{operation.upper()} {match[4].lower()}"


class TracedCursor(cursor):
    def execute(self, query, vars=None):
        label = query_label(query)
        if label is None:
            return super().execute(query, vars)
        with span("postgresql.query", kind=SpanKind.CLIENT, attributes={
            "db.system.name": "postgresql", "logiandes.db.query": label,
        }):
            return super().execute(query, vars)


def db_pool():
    global _POOL
    with _POOL_LOCK:
        if _POOL is None:
            try:
                minconn = int(os.getenv("PGPOOL_MIN", "1"))
                maxconn = int(os.getenv("PGPOOL_MAX", "3"))
            except ValueError:
                raise ValueError("PGPOOL_MIN and PGPOOL_MAX must be integers") from None
            if not 1 <= minconn <= maxconn:
                raise ValueError("Require 1 <= PGPOOL_MIN <= PGPOOL_MAX")
            _POOL = ThreadedConnectionPool(
                minconn=minconn,
                maxconn=maxconn,
                host=os.getenv("PGHOST", "10.0.21.2"),
                port=int(os.getenv("PGPORT", "5432")),
                dbname=os.getenv("PGDATABASE", "postgres"),
                user=os.environ["PGUSER"],
                password=os.environ["PGPASSWORD"],
                connect_timeout=10,
                cursor_factory=TracedCursor,
                application_name=f"logi-t5-{os.getenv('SERVICE_ROLE', 'cli')}",
            )
        return _POOL


@contextlib.contextmanager
def transaction():
    with span("postgresql.transaction", kind=SpanKind.CLIENT, attributes={"db.system.name": "postgresql"}):
        pool = db_pool()
        conn = pool.getconn()
        try:
            with conn:
                with conn.cursor() as cur:
                    yield cur
        finally:
            pool.putconn(conn, close=bool(conn.closed))


def rmq_conn():
    names = [("rmq-a", "10.0.21.10"), ("rmq-b", "10.0.21.11"), ("rmq-lb", "10.0.21.2")]
    ca = os.getenv("RMQ_CA", "/srv/ca.crt")
    context = ssl.create_default_context(cafile=ca)
    context.verify_mode = ssl.CERT_REQUIRED
    context.check_hostname = True
    user = os.environ["RMQ_USER"]
    password = os.environ["RMQ_PASSWORD"]
    params = [
        pika.ConnectionParameters(
            host=ip, port=5671, virtual_host="/",
            credentials=pika.PlainCredentials(user, password),
            ssl_options=pika.SSLOptions(context, server_hostname=name),
            heartbeat=30, blocked_connection_timeout=30,
            socket_timeout=15, connection_attempts=1,
        ) for name, ip in names
    ]
    return pika.BlockingConnection(params)


def publisher_channel(connection):
    ch = connection.channel()
    ch.confirm_delivery()
    return ch


def publish(ch, exchange, key, payload, message_id):
    properties = pika.BasicProperties(
        delivery_mode=2,
        content_type="application/json",
        message_id=str(message_id),
        headers=trace_headers() or None,
        timestamp=int(time.time()),
        type=key,
    )
    # En Pika BlockingChannel, un ACK no devuelve True. Un NACK o retorno genera excepcion.
    ch.basic_publish(
        exchange=exchange,
        routing_key=key,
        body=json.dumps(payload, separators=(",", ":")).encode("utf-8"),
        properties=properties,
        mandatory=True,
    )


def emit(cur, pedido_id, exchange, routing_key, extra=None):
    message_id = uuid.uuid4()
    body = {"v": 1, "pedido_id": pedido_id, "tipo": routing_key}
    if extra:
        body.update(extra)
    with span("outbox.enqueue"):
        cur.execute(
            "INSERT INTO logi_t5.outbox(message_id,pedido_id,exchange,routing_key,cuerpo) "
            "VALUES (%s,%s,%s,%s,%s::jsonb)",
            (str(message_id), pedido_id, exchange, routing_key, json.dumps(outbox_body(body))),
        )
    return message_id


def processed_once(cur, service, message_id, pedido_id):
    cur.execute(
        "INSERT INTO logi_t5.mensajes_procesados(servicio,message_id,pedido_id) "
        "VALUES (%s,%s::uuid,%s) ON CONFLICT DO NOTHING RETURNING 1",
        (service, message_id, pedido_id),
    )
    return bool(cur.fetchone())


def saga_state(cur, pedido_id, expected, next_state, cause):
    cur.execute("SELECT estado FROM logi_t5.sagas WHERE pedido_id=%s FOR UPDATE", (pedido_id,))
    row = cur.fetchone()
    if not row or row[0] != expected:
        return False
    cur.execute(
        "UPDATE logi_t5.sagas SET estado=%s, actualizado_en=now() WHERE pedido_id=%s",
        (next_state, pedido_id),
    )
    cur.execute(
        "INSERT INTO logi_t5.saga_transiciones(pedido_id,anterior,siguiente,causa) "
        "VALUES (%s,%s,%s,%s)",
        (pedido_id, expected, next_state, cause),
    )
    return True


def fmt_time():
    return datetime.now().isoformat(timespec="seconds")
