from .core import emit, saga_state


def apply_saga(cur, pedido_id, kind, message_id):
    if kind == "pedido.creado":
        if saga_state(cur, pedido_id, "NUEVA", "ESPERANDO_CUPO", kind):
            emit(cur, pedido_id, "logiandes.comandos", "cmd.cupo.reservar")
    elif kind == "cupo.reservado":
        if saga_state(cur, pedido_id, "ESPERANDO_CUPO", "ESPERANDO_VEHICULO", kind):
            emit(cur, pedido_id, "logiandes.comandos", "cmd.despacho.asignar")
    elif kind == "cupo.rechazado":
        if saga_state(cur, pedido_id, "ESPERANDO_CUPO", "CANCELADO", kind):
            cur.execute("UPDATE logi_t5.pedidos SET estado='CANCELADO' WHERE id=%s", (pedido_id,))
            emit(cur, pedido_id, "logiandes.eventos", "pedido.cancelado", {"motivo": "SIN_CREDITO"})
    elif kind == "despacho.asignado":
        if saga_state(cur, pedido_id, "ESPERANDO_VEHICULO", "CONFIRMADO", kind):
            cur.execute("UPDATE logi_t5.pedidos SET estado='CONFIRMADO' WHERE id=%s", (pedido_id,))
            emit(cur, pedido_id, "logiandes.eventos", "pedido.confirmado")
    elif kind == "despacho.sin_vehiculo":
        if saga_state(cur, pedido_id, "ESPERANDO_VEHICULO", "COMPENSANDO_CUPO", kind):
            emit(cur, pedido_id, "logiandes.comandos", "cmd.cupo.liberar")
    elif kind == "cupo.liberado":
        if saga_state(cur, pedido_id, "COMPENSANDO_CUPO", "CANCELADO", kind):
            cur.execute("UPDATE logi_t5.pedidos SET estado='CANCELADO' WHERE id=%s", (pedido_id,))
            emit(cur, pedido_id, "logiandes.eventos", "pedido.cancelado", {"motivo": "SIN_VEHICULO"})


def apply_credito(cur, pedido_id, kind, message_id):
    if kind == "cmd.cupo.reservar":
        cur.execute("SELECT credito_disponible FROM logi_t5.pedidos WHERE id=%s", (pedido_id,))
        row = cur.fetchone()
        if not row:
            raise ValueError(f"Pedido no encontrado {pedido_id}")
        if row[0]:
            cur.execute(
                "INSERT INTO logi_t5.reservas_cupo(pedido_id,estado) VALUES (%s,'RESERVADO') "
                "ON CONFLICT (pedido_id) DO UPDATE SET estado='RESERVADO',actualizado_en=now()",
                (pedido_id,),
            )
            emit(cur, pedido_id, "logiandes.eventos", "cupo.reservado")
        else:
            emit(cur, pedido_id, "logiandes.eventos", "cupo.rechazado")
    elif kind == "cmd.cupo.liberar":
        cur.execute(
            "UPDATE logi_t5.reservas_cupo SET estado='LIBERADO',actualizado_en=now() WHERE pedido_id=%s",
            (pedido_id,),
        )
        emit(cur, pedido_id, "logiandes.eventos", "cupo.liberado")


def apply_despacho(cur, pedido_id, kind, message_id):
    if kind == "cmd.despacho.asignar":
        cur.execute("SELECT vehiculo_disponible FROM logi_t5.pedidos WHERE id=%s", (pedido_id,))
        row = cur.fetchone()
        if not row:
            raise ValueError(f"Pedido no encontrado {pedido_id}")
        if row[0]:
            cur.execute(
                "INSERT INTO logi_t5.asignaciones(pedido_id,vehiculo_id) VALUES (%s,%s) "
                "ON CONFLICT (pedido_id) DO NOTHING",
                (pedido_id, f"VEH-{pedido_id:06d}"),
            )
            emit(cur, pedido_id, "logiandes.eventos", "despacho.asignado")
        else:
            emit(cur, pedido_id, "logiandes.eventos", "despacho.sin_vehiculo")
    elif kind == "cmd.despacho.liberar":
        cur.execute("UPDATE logi_t5.asignaciones SET estado='LIBERADO' WHERE pedido_id=%s", (pedido_id,))
        emit(cur, pedido_id, "logiandes.eventos", "despacho.liberado")


def apply_rastreo(cur, pedido_id, kind, message_id):
    cur.execute(
        "INSERT INTO logi_t5.rastreo_eventos(message_id,pedido_id,tipo) VALUES (%s::uuid,%s,%s) "
        "ON CONFLICT DO NOTHING",
        (message_id, pedido_id, kind),
    )


def apply_facturacion(cur, pedido_id, kind, message_id):
    # Facturas unicas: una factura por pedido confirmado.
    if kind == "pedido.confirmado":
        cur.execute(
            "INSERT INTO logi_t5.facturas(pedido_id,numero) VALUES (%s,%s) "
            "ON CONFLICT (pedido_id) DO NOTHING",
            (pedido_id, f"FAC-{pedido_id:08d}"),
        )


def apply_notificaciones(cur, pedido_id, kind, message_id):
    # Efecto persistente simulado: no se envian correos reales en el laboratorio.
    cur.execute(
        "INSERT INTO logi_t5.notificaciones(message_id,pedido_id,tipo) VALUES (%s::uuid,%s,%s) "
        "ON CONFLICT DO NOTHING",
        (message_id, pedido_id, kind),
    )


HANDLERS = {
    "saga": ("q.saga", apply_saga),
    "credito": ("q.credito", apply_credito),
    "despacho": ("q.despacho", apply_despacho),
    "rastreo": ("q.rastreo", apply_rastreo),
    "facturacion": ("q.facturacion", apply_facturacion),
    "notificaciones": ("q.notificaciones", apply_notificaciones),
}
