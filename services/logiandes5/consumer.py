import json
import logging
import os
import time
import uuid
import pika
from opentelemetry import trace
from opentelemetry.trace import SpanKind, StatusCode
from .core import transaction, rmq_conn, publisher_channel, publish, processed_once
from .domains import HANDLERS
from . import worker_health
from .telemetry import extract_context, span, trace_headers

LOG = logging.getLogger("logiandes5.consumer")
EVENT_ROLES = {"saga", "rastreo", "facturacion", "notificaciones"}
DELAYS = (5, 30, 120)
READINESS_TICK_SECONDS = 5


def _consume_with_readiness(conn, ch, queue, callback, role):
    tag = ch.basic_consume(queue=queue, on_message_callback=callback, auto_ack=False)
    active = True

    def tick():
        if active and conn.is_open and ch.is_open:
            worker_health.refresh()
            conn.call_later(READINESS_TICK_SECONDS, tick)
        elif active:
            worker_health.clear()

    def on_cancel(frame):
        nonlocal active
        if frame.method.consumer_tag == tag:
            active = False
            worker_health.clear()

    try:
        ch.add_on_cancel_callback(on_cancel)
        conn.call_later(0, tick)
        LOG.info("Consumidor %s escuchando %s", role, queue)
        ch.start_consuming()
    finally:
        active = False
        worker_health.clear()


def consume(role):
    if role not in HANDLERS:
        raise ValueError(f"Rol desconocido {role}")
    queue, handler = HANDLERS[role]
    readiness_enabled = os.getenv("AMQP_READINESS_ENABLED") == "1"
    if readiness_enabled:
        worker_health.clear()
    while True:
        conn = None
        try:
            conn = rmq_conn()
            ch = publisher_channel(conn)  # Confirms de reenvio; compatible con basic_ack.
            ch.basic_qos(prefetch_count=10)

            def callback(channel, method, properties, body):
                with span(
                    "rabbitmq.process", context=extract_context(properties.headers), kind=SpanKind.CONSUMER,
                    attributes={
                        "messaging.system": "rabbitmq", "messaging.destination.name": queue,
                        "logiandes.business.role": role,
                    },
                ):
                    process_delivery(channel, method, properties, body)

            def process_delivery(channel, method, properties, body):
                raw_id = properties.message_id
                try:
                    message_id = str(uuid.UUID(raw_id))
                    data = json.loads(body)
                    pedido_id = int(data["pedido_id"])
                    kind = data["tipo"]
                    if data.get("v") != 1 or not pedido_id or kind != method.routing_key:
                        raise ValueError("Evento sin version, pedido o tipo validos")
                except Exception:
                    trace.get_current_span().set_status(StatusCode.ERROR)
                    LOG.exception("Mensaje invalido en %s, enviado a DLQ", role)
                    channel.basic_reject(delivery_tag=method.delivery_tag, requeue=False)
                    return

                try:
                    current_span = trace.get_current_span()
                    current_span.set_attribute("logiandes.order.id", pedido_id)
                    current_span.set_attribute("logiandes.event.type", kind)
                    with transaction() as cur:
                        first_delivery = processed_once(cur, role, message_id, pedido_id)
                        if first_delivery:
                            handler(cur, pedido_id, kind, message_id)
                    # ACK solamente despues del COMMIT PostgreSQL.
                    channel.basic_ack(delivery_tag=method.delivery_tag)
                    current_span.set_attribute(
                        "logiandes.delivery.outcome", "processed" if first_delivery else "duplicate",
                    )
                except Exception:
                    trace.get_current_span().set_status(StatusCode.ERROR)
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
                    # Fallar cerrado: SIN confirm del broker NO ACK del mensaje original.
                    exchange = f"logiandes.reintentos.{delay}s"
                    with span("rabbitmq.retry", kind=SpanKind.PRODUCER, attributes={
                        "messaging.system": "rabbitmq", "messaging.destination.name": exchange,
                        "logiandes.retry.attempt": attempt + 1,
                    }):
                        retry_props = pika.BasicProperties(
                            delivery_mode=2, content_type="application/json", message_id=message_id,
                            headers={"x-attempt": attempt + 1, **trace_headers()},
                        )
                        channel.basic_publish(
                            exchange=exchange, routing_key=method.routing_key,
                            body=body, properties=retry_props, mandatory=True,
                        )
                    channel.basic_ack(delivery_tag=method.delivery_tag)
                    LOG.warning("Reintento de %s programado en %ss", message_id, delay)

            if readiness_enabled:
                _consume_with_readiness(conn, ch, queue, callback, role)
            else:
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
