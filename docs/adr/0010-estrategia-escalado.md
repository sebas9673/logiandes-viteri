# ADR-0010 — Estrategia de escalado de LogiAndes

**Estado:** implementado con validación parcial en laboratorio · **Fecha:** 2026-12-16.

## Contexto

Saga acepta pedidos con JWT y confirma el pedido, la SAGA y el Outbox en PostgreSQL. Los consumidores de Tarea 5 procesan RabbitMQ con ACK manual e idempotencia. El nodo único de K3s tiene 4 GiB. Al cierre del 19/12 APP A es Leader y APP B Sync Standby con lag 0.

## Decisión

Escalar Saga de 2 a 3 réplicas mediante HPA. La configuración versionada usa CPU del contenedor `api` al 60 %, 3 POST/s por pod y estabilización de bajada de 180 s. Recolectar métricas por identidad mTLS en un puerto dedicado. Facturación y Notificaciones usan KEDA de 0 a 2 réplicas con objetivo de 20 mensajes listos por réplica y sondeo cada 15 s. Para Rastreo se incorpora un piso de 1 y un máximo de 2 para reducir el arranque en frío del seguimiento. Pausar los consumidores Docker equivalentes durante el traslado.

k6 recolecta latencia en el borde y Prometheus mide Saga. El cliente de carga solicita tokens a Keycloak con `client_credentials`, con vigencia observada de 299 s y renovación por VU cuando quedan menos de 60 s. La validación de firma, emisor, audiencia y roles sigue definida por el [ADR 0008](0008-validacion-jwt.md).

## Evidencia disponible

La rampa registró 1.499 HTTP 201 y p95 de 35,25 ms con HPA 2→3→2. En el pico se observaron 1.169 HTTP 201 y p95 de 21,92 ms con HPA 2→3. Facturación y Notificaciones escalaron 0→2→0 en una observación previa.

Tras la primera corrida interrumpida de Tarea 7, la sostenida final completó 20 minutos con 4.801 pedidos HTTP 201, una media de 4,0007896 pedidos/s y p95 de pedidos de 21,5898 ms. Las 75 solicitudes de autenticación elevaron el total a 4.876 solicitudes HTTP, con 0 % de errores HTTP. [Resultados históricos](../tarea7/resultados.md)

El 18/12, el pico del Proyecto Final produjo 11,8958 HTTP 201/s. En la corrida completa hubo 11 errores y 14 descartes, por lo que no cumplió sus umbrales. Prometheus mostró 2→3 réplicas de Saga y retorno de los tres consumidores, incluido Rastreo, a sus mínimos observados. Siguen pendientes el descenso de Saga, el diagnóstico de las oscilaciones de disponibilidad AMQP y una comparación con ventanas equivalentes. [Jornada](../proyecto-final/resultados.md#18-de-diciembre-de-2026)

## Consecuencias

Más réplicas pueden presionar PostgreSQL, RabbitMQ, Keycloak y el nodo único. El material de prueba crea pedidos reales y debe identificarse para reconciliarlos. Escalar por cola depende de la conectividad AMQPS y de las colas quorum disponibles. Los límites iniciales, la disponibilidad de los componentes y el comportamiento de escalado requieren validación en K3s. [Procedimiento y reversión](../tarea7/README.md)
