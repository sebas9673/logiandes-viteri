import logging
import time
from opentelemetry.trace import SpanKind

from .core import transaction, rmq_conn, publisher_channel, publish
from .telemetry import OUTBOX_CONTEXT, extract_context, span

LOG = logging.getLogger("logiandes5.relay")


def publish_pending(cur, channel, row):
    outbox_id, message_id, exchange, key, stored_body = row
    body = stored_body.copy() if isinstance(stored_body, dict) else stored_body
    parent = extract_context(body.pop(OUTBOX_CONTEXT, None) if isinstance(body, dict) else None)
    with span("rabbitmq.publish", context=parent, kind=SpanKind.PRODUCER,
              attributes={"messaging.system": "rabbitmq", "messaging.destination.name": exchange}):
        # Confirm broker ANTES de marcar enviado; posible reenvio tras crash.
        publish(channel, exchange, key, body, message_id)
        cur.execute(
            "UPDATE logi_t5.outbox SET enviado_en=now(),intentos=intentos+1 WHERE id=%s",
            (outbox_id,),
        )


def run_relay():
    # Un solo relay activo basta para el laboratorio; SKIP LOCKED permite replicas.
    while True:
        conn = None
        try:
            conn = rmq_conn()
            channel = publisher_channel(conn)
            LOG.info("Relay conectado a RabbitMQ")
            while True:
                published = 0
                with transaction() as cur:
                    cur.execute(
                        "SELECT id,message_id,exchange,routing_key,cuerpo FROM logi_t5.outbox "
                        "WHERE enviado_en IS NULL ORDER BY id LIMIT 25 FOR UPDATE SKIP LOCKED"
                    )
                    rows = cur.fetchall()
                    for row in rows:
                        publish_pending(cur, channel, row)
                        published += 1
                if published == 0:
                    time.sleep(.35)
                elif published > 0:
                    LOG.info("Lote confirmado: %s", published)
        except (KeyboardInterrupt, SystemExit):
            raise
        except Exception:
            LOG.exception("Relay desconectado; se reintentara sin marcar outbox como enviado")
            time.sleep(3)
        finally:
            if conn and conn.is_open:
                conn.close()
