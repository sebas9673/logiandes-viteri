# ADR 0006 — Coordinación de la SAGA de pedidos

**Estado:** Aceptado e implementado en laboratorio · 10-12-2026 · Conciliación de carga comprobada el 18/12. Recuperación final y reentrega aislada pendientes.

## Contexto

Un pedido necesita reservar cupo de crédito y asignar un vehículo antes de confirmarse. Estos pasos no forman una sola transacción de base distribuida. Si no hay vehículo disponible después de reservar cupo, hay que compensar el cupo antes de cancelar el pedido. No asumimos aislamiento entre pasos: otros servicios pueden observar estados intermedios.

## Decisión

Adoptamos **orquestación asíncrona** mediante un consumidor SAGA dedicado y su estado persistido en PostgreSQL. El orquestador consume `pedido.creado`, envía `cmd.cupo.reservar` y espera `cupo.reservado` o `cupo.rechazado`. Con reserva exitosa envía `cmd.despacho.asignar`; ante `despacho.asignado` confirma. Ante `despacho.sin_vehiculo` inicia `cmd.cupo.liberar`, espera `cupo.liberado` y finalmente cancela. Al rechazo de crédito, cancela sin liberar un recurso nunca reservado. No se libera un vehículo que no llegó a asignarse.

La clasificación de Ford, Richards, Sadalage y Dehghani corresponde a **Parallel Saga (aeo)**: comunicación asíncrona, consistencia eventual y flujo orquestado. El término «parallel» de la taxonomía no implica que estos pasos dependientes deban ejecutarse simultáneamente.

## Consecuencias y compensaciones

- **Coordinación:** el orquestador introduce una responsabilidad central, pero facilita razonar sobre el orden de compensaciones, el estado final y el seguimiento de errores.
- **Acoplamiento:** servicios conocen eventos y comandos JSON versionados, no llamadas HTTP directas; conocen los contratos de dominio, por lo que no se elimina el acoplamiento semántico.
- **Confiabilidad:** cada transición escribe estado y outbox en una transacción local; productores usan publisher confirms; consumidores deduplican `message_id` dentro de la transacción del efecto y hacen ACK al confirmar la transacción.
- **Errores:** los reintentos de 5, 30 y 120 segundos para fallos transitorios de consumidores de eventos están implementados. Su ejecución temporizada todavía no se ha medido de forma aislada. Los errores persistentes pasan a la DLQ para intervención. Una DLQ con mensajes SAGA puede impedir estado terminal y debe tratarse como alarma operativa.
- **Escalabilidad:** las colas separadas permiten ampliar consumidores, pero la máquina de estados y las reservas serializan las decisiones por pedido. El entorno sin KVM debe medirse antes de afirmar 50 pedidos/s sostenidos.
- **Costo de simplificación:** los servicios de esta práctica comparten la misma instancia PostgreSQL; un despliegue real separaría propietarios de datos y conexiones por dominio.

**Referencias para revisión del estudiante:** Ford et al., *Software Architecture: The Hard Parts*, cap. 12, clasificación de sagas y patrones compensatorios; documentación de RabbitMQ 4.2 sobre confirmaciones, DLX y quorum queues.
