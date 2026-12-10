import logging
import time
import uuid
from .core import transaction, emit

LOG = logging.getLogger("logiandes5.producer")


def create_order(n, fail_vehicle=False, fail_credit=False):
    reference = str(uuid.uuid4())
    with transaction() as cur:
        cur.execute(
            "INSERT INTO logi_t5.pedidos(referencia,cliente,importe,credito_disponible,vehiculo_disponible) "
            "VALUES (%s,%s,%s,%s,%s) RETURNING id",
            (reference, f"Cliente-{n}", 100 + (n % 20), not fail_credit, not fail_vehicle),
        )
        pedido_id = cur.fetchone()[0]
        cur.execute("INSERT INTO logi_t5.sagas(pedido_id) VALUES (%s)", (pedido_id,))
        emit(cur, pedido_id, "logiandes.eventos", "pedido.creado")
    return pedido_id


def make_orders(count=10, rate=0, fail_every=10, fail_credit_every=0):
    start = time.monotonic()
    produced = 0
    for i in range(count):
        if rate:
            expected = start + i / rate
            delay = expected - time.monotonic()
            if delay > 0:
                time.sleep(delay)
        order_id = create_order(
            i,
            fail_vehicle=bool(fail_every and (i + 1) % fail_every == 0),
            fail_credit=bool(fail_credit_every and (i + 1) % fail_credit_every == 0),
        )
        produced += 1
        if produced % 100 == 0:
            LOG.info("Pedidos: %d ultimo_id=%s", produced, order_id)
    duration = time.monotonic() - start
    LOG.info("Final: %d pedidos, %.2fs, %.2f pedidos/s REALES", produced, duration, produced / max(duration, .01))
    return produced, duration
