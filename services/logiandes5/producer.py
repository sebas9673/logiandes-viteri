import logging
import time
import uuid

from psycopg2.extras import Json, execute_values

from .core import transaction, emit
from .telemetry import outbox_body

LOG = logging.getLogger("logiandes5.producer")


def create_order(n, fail_vehicle=False, fail_credit=False):
    return persist_order(
        f"Cliente-{n}", 100 + (n % 20),
        credit_available=not fail_credit, vehicle_available=not fail_vehicle,
    )


def persist_order(cliente, importe, *, credit_available=True, vehicle_available=True):
    reference = str(uuid.uuid4())
    with transaction() as cur:
        cur.execute(
            "INSERT INTO logi_t5.pedidos(referencia,cliente,importe,credito_disponible,vehiculo_disponible) "
            "VALUES (%s,%s,%s,%s,%s) RETURNING id",
            (reference, cliente, importe, credit_available, vehicle_available),
        )
        pedido_id = cur.fetchone()[0]
        cur.execute("INSERT INTO logi_t5.sagas(pedido_id) VALUES (%s)", (pedido_id,))
        emit(cur, pedido_id, "logiandes.eventos", "pedido.creado")
    return pedido_id


def create_batch(offset, size, fail_every, fail_credit_every):
    """Pedidos, estado SAGA y outbox se confirman o revierten juntos."""
    orders = []
    for n in range(offset, offset + size):
        orders.append((
            str(uuid.uuid4()), f"Cliente-{n}", 100 + (n % 20),
            not bool(fail_credit_every and (n + 1) % fail_credit_every == 0),
            not bool(fail_every and (n + 1) % fail_every == 0),
        ))

    with transaction() as cur:
        execute_values(
            cur,
            "INSERT INTO logi_t5.pedidos(referencia,cliente,importe,credito_disponible,vehiculo_disponible) "
            "VALUES %s RETURNING id",
            orders,
            page_size=size,
        )
        ids = [row[0] for row in cur.fetchall()]
        if len(ids) != size:
            raise RuntimeError("La insercion del lote no devolvio todos los pedidos")
        execute_values(
            cur, "INSERT INTO logi_t5.sagas(pedido_id) VALUES %s",
            [(pedido_id,) for pedido_id in ids], page_size=size,
        )
        outbox = [
            (str(uuid.uuid4()), pedido_id, "logiandes.eventos", "pedido.creado",
             Json(outbox_body({"v": 1, "pedido_id": pedido_id, "tipo": "pedido.creado"})))
            for pedido_id in ids
        ]
        execute_values(
            cur,
            "INSERT INTO logi_t5.outbox(message_id,pedido_id,exchange,routing_key,cuerpo) VALUES %s",
            outbox, page_size=size,
        )
    return ids[-1]


def make_orders(count=10, rate=0, fail_every=10, fail_credit_every=0, batch_size=1):
    if batch_size < 1 or batch_size > 100:
        raise ValueError("batch_size debe estar entre 1 y 100")
    start = time.monotonic()
    produced = 0
    for i in range(0, count, batch_size):
        if rate:
            expected = start + i / rate
            delay = expected - time.monotonic()
            if delay > 0:
                time.sleep(delay)
        size = min(batch_size, count - i)
        if size == 1:
            order_id = create_order(
                i,
                fail_vehicle=bool(fail_every and (i + 1) % fail_every == 0),
                fail_credit=bool(fail_credit_every and (i + 1) % fail_credit_every == 0),
            )
        else:
            order_id = create_batch(i, size, fail_every, fail_credit_every)
        produced += size
        if produced % 100 == 0 or produced == count:
            LOG.info("Pedidos: %d ultimo_id=%s", produced, order_id)
    # Una tasa objetivo de 50/s durante N pedidos dura N/50 segundos,
    # incluso si el ultimo lote se confirma antes del final del intervalo.
    if rate:
        delay = start + count / rate - time.monotonic()
        if delay > 0:
            time.sleep(delay)
    duration = time.monotonic() - start
    LOG.info("Final: %d pedidos, %.2fs, %.2f pedidos/s REALES", produced, duration, produced / max(duration, .01))
    return produced, duration
