# ADR-0011 — Observabilidad correlacionada del flujo de pedidos

**Estado:** implementado y validado localmente · **Fecha:** 2026-12-17.

La instrumentación conserva el contexto W3C en la misma transacción del Outbox. Relay y reintentos lo propagan por cabeceras AMQPS y los logs JSON llevan `trace_id` cuando hay un span activo. El Collector recibe trazas y logs, Tempo almacena trazas y Loki centraliza logs. Los agentes Docker envían por mTLS. Se reutilizan Prometheus y Grafana.

El p95 de PostgreSQL mide la latencia de `cursor.execute` vista por la aplicación. Los atributos de spans usan etiquetas acotadas por operación y tabla. La configuración excluye cuerpos de pedidos, parámetros SQL y credenciales de la telemetría. El presupuesto de error interno de Saga usa una ventana de laboratorio de 24 horas. Los bloqueos del WAF se presentan aparte.

Las comprobaciones locales cubren el histograma SQL, las reglas de alerta y consultas sobre datos sintéticos. La correlación en las VMs, los recursos reales y la entrega de alertas se verifican en una ventana posterior. [Configuración y runbooks](../../observability/README.md)
