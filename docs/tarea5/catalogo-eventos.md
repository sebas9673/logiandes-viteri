# Catálogo de eventos y comandos — LogiAndes Tarea 5

**Contrato JSON v1.** Todos los mensajes incluyen en las propiedades AMQP `message_id` UUID, `delivery_mode=2`, `content_type=application/json`, y cuerpo `{"v":1,"pedido_id":123,"tipo":"pedido.creado"}`. Al ser eventos, no incorporan credenciales ni datos personales. La clave de enrutamiento es igual a `tipo`. Los eventos se publican en `logiandes.eventos`; los comandos en `logiandes.comandos`.

| Mensaje | Publicador | Destinatarios principales | Efecto |
|---|---|---|---|
| `pedido.creado` | Pedidos / outbox | SAGA, rastreo, notificaciones | Inicia secuencia |
| `cmd.cupo.reservar` | SAGA | Crédito | Reserva cupo |
| `cupo.reservado` | Crédito | SAGA, notificaciones | Solicita despacho |
| `cupo.rechazado` | Crédito | SAGA, notificaciones | Cancela sin compensación |
| `cmd.despacho.asignar` | SAGA | Despacho | Asigna vehículo |
| `despacho.asignado` | Despacho | SAGA, rastreo, notificaciones | Confirma pedido |
| `despacho.sin_vehiculo` | Despacho | SAGA, notificaciones | Inicia compensación |
| `cmd.cupo.liberar` | SAGA | Crédito | Deshace reserva |
| `cupo.liberado` | Crédito | SAGA, notificaciones | Cancela pedido |
| `pedido.confirmado` | SAGA | Rastreo, facturación, notificaciones | Genera factura única |
| `pedido.cancelado` | SAGA | Rastreo, facturación, notificaciones | Estado terminal |

**Rutas de error:** por dominio hacia `logiandes.dlx` y su `q.dlq.<dominio>`; eventos con fallos transitorios pueden usar `logiandes.reintentos.{5s,30s,120s}` y vuelven a `logiandes.eventos` al vencer TTL. Los comandos retornan directamente a sus colas y usan el `delivery-limit` del broker para terminar en DLQ si son irrecuperables. La compensación de vehículo existe solo si efectivamente se asignó; el escenario probado «no hay vehículo» no llega a ese estado.
