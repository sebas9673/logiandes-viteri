import json
import logging
import time
import uuid
import pika
from .core import transaction, rmq_conn, publisher_channel, publish, processed_once
from .domains import HANDLERS

LOG = logging.getLogger("logiandes5.consumer")
EVENT_ROLES = {"saga", "rastreo", "facturacion", "notificaciones"}
DELAYS = (5, 30, 120)


def consume(role):
    if role not in HANDLERS:
        raise ValueError(f"Rol desconocido {role}")
    queue, handler = HANDLERS[role]
    while True:
        conn = None
        try:
            conn = rmq_conn()
            ch = publisher_channel(conn)  # Confirms de reenvio; compatible con basic_ack.
            ch.basic_qos(prefetch_count=10)

            def callback(channel, method, properties, body):
                raw_id = properties.message_id
                try:
                    message_id = str(uuid.UUID(raw_id))
                    data = json.loads(body)
                    pedido_id = int(data["pedido_id"])
                    kind = data["tipo"]
                    if data.get("v") != 1 or not pedido_id or kind != method.routing_key:
                        raise ValueError("Evento sin version, pedido o tipo validos")
                except Exception:
                    LOG.exception("Mensaje invalido en %s, enviado a DLQ", role)
                    channel.basic_reject(delivery_tag=method.delivery_tag, requeue=False)
                    return

                try:
                    with transaction() as cur:
                        if processed_once(cur, role, message_id, pedido_id):
                            handler(cur, pedido_id, kind, message_id)
                    # ACK solamente despues del COMMIT PostgreSQL.
                    channel.basic_ack(delivery_tag=method.delivery_tag)
                except Exception:
                    LOG.exception("Fallo procesando %s en %s", message_id, role)
                    if role not in EVENT_ROLES:
                        # Los comandos regresan a la cola original; delivery-limit -> DLQ.
                        channel.basic_nack(delivery_tag=method.delivery_tag, requeue=True)
                        return
                    attempt = int((properties.headers or {}).get("x-attempt", 0))
                    if attempt >= len(DELAYS):
                        channel.basic_reject(delivery_tag=method.delivery_tag, requeue=False)
                        LOG.error("ALERTA: agotados reintentos; mensaje %s en DLQ %s", message_id, role)
                        return
                    delay = DELAYS[attempt]
                    retry_props = pika.BasicProperties(
                        delivery_mode=2,
                        content_type="application/json",
                        message_id=message_id,
                        headers={"x-attempt": attempt + 1},
                    )
                    # Fallar cerrado: SIN confirm del broker NO ACK del mensaje original.
                    ok = channel.basic_publish(
                        exchange=f"logiandes.reintentos.{delay}s",
                        routing_key=method.routing_key,
                        body=body,
                        properties=retry_props,
                        mandatory=True,
                    )
                    if not ok:
                        raise RuntimeError("Reintento no confirmado por RabbitMQ")
                    channel.basic_ack(delivery_tag=method.delivery_tag)
                    LOG.warning("Reintento de %s programado en %ss", message_id, delay)

            ch.basic_consume(queue=queue, on_message_callback=callback, auto_ack=False)
            LOG.info("Consumidor %s escuchando %s", role, queue)
            ch.start_consuming()
        except (KeyboardInterrupt, SystemExit):
            raise
        except Exception:
            LOG.exception("Consumidor %s desconectado; vuelve a conectar", role)
            time.sleep(3)
        finally:
            if conn and conn.is_open:
                conn.close()
