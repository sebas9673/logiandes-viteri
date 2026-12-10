import logging
import time
from .core import transaction, rmq_conn, publisher_channel, publish

LOG = logging.getLogger("logiandes5.relay")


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
                    for outbox_id, message_id, exchange, key, body in rows:
                        # Confirm broker ANTES de marcar enviado; posible reenvio tras crash.
                        publish(channel, exchange, key, body, message_id)
                        cur.execute(
                            "UPDATE logi_t5.outbox SET enviado_en=now(),intentos=intentos+1 WHERE id=%s",
                            (outbox_id,),
                        )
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
