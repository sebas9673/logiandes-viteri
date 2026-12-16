# ADR-0010 — Estrategia de escalado de LogiAndes

**Estado:** propuesto para validación en el laboratorio · **Fecha:** 2026-12-16.

## Contexto

Saga acepta pedidos con JWT y confirma el pedido, la SAGA y el Outbox en PostgreSQL. Los consumidores de Tarea 5 procesan RabbitMQ con ACK manual e idempotencia. El nodo único de K3s tiene 4 GiB. APP B mantiene la base primaria y la réplica de APP A sigue pendiente por WAL.

## Decisión

Escalar Saga mediante HPA con CPU del contenedor y RPS de pedidos por pod. Recolectar métricas por identidad mTLS en un puerto dedicado. Separar el escalado de Facturación y Notificaciones mediante KEDA y la profundidad de las colas AMQPS. Mantener Rastreo como control manual y pausar temporalmente solo sus consumidores Docker equivalentes durante las pruebas.

Limitar Saga a tres réplicas y cada consumidor KEDA a dos inicialmente. Recolectar resultados al borde con k6 y desde Saga con Prometheus, además de capacidad del nodo y profundidad de colas. Usar los resultados para ajustar umbrales y capacidad antes de evaluar SLO.

## Consecuencias

Más réplicas pueden presionar PostgreSQL, RabbitMQ, Keycloak y el nodo único. El material de prueba crea pedidos reales y debe identificarse para reconciliarlos. Escalar por cola depende de la conectividad AMQPS y de las colas quorum disponibles. Los límites iniciales, la disponibilidad de los componentes y el comportamiento de escalado requieren validación en K3s. [Procedimiento y reversión](../tarea7/README.md)
