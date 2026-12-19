# ADR-0011 — Observabilidad correlacionada del flujo de pedidos

**Estado:** implementado y comprobado parcialmente en laboratorio · **Fecha:** 2026-12-17.

La instrumentación conserva el contexto W3C en la misma transacción del Outbox. Relay y reintentos lo propagan por cabeceras AMQPS y los logs JSON llevan `trace_id` cuando hay un span activo. El Collector recibe trazas y logs, Tempo almacena trazas y Loki centraliza logs. Los agentes Docker envían por mTLS. Se reutilizan Prometheus y Grafana.

El p95 de PostgreSQL mide la latencia de `cursor.execute` vista por la aplicación. Los atributos de spans usan etiquetas acotadas por operación y tabla. La configuración excluye cuerpos de pedidos, parámetros SQL y credenciales de la telemetría. El presupuesto de error interno de Saga usa una ventana de laboratorio de 24 horas. Los bloqueos del WAF se presentan aparte.

El 18/12 el receptor registró activación y resolución de ambas alertas. Se recuperaron las series SQL y la traza parcial y los logs del pedido 24816. Sigue pendiente una traza completa del humo, con todos los roles de negocio y propagación por Relay. [Jornada](../proyecto-final/jornada-tarea8.md) [Configuración y runbooks](../../observability/README.md)
