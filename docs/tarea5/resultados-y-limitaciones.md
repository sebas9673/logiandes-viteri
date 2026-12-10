# Tarea 5 — Resultados y limitaciones observados

**Corte de evidencia:** 10 de diciembre de 2026. Fuente: terminales del laboratorio LogiAndes y consultas a `logi_t5.*`. Estos resultados se han registrado tal como ocurrieron; no son cifras simuladas ni se extrapolan resultados de procesamiento.

## Arquitectura implementada

| Máquina | Servicios de la Tarea 5 | Infraestructura conservada de tareas anteriores |
| --- | --- | --- |
| APP A (VM 210; 10.0.21.10) | RabbitMQ `rmq-a`; relay outbox; SAGA; crédito; despacho; productor CLI | PostgreSQL/Patroni, MinIO, etcd |
| APP B (VM 211; 10.0.21.11) | RabbitMQ `rmq-b`; rastreo; facturación; notificaciones | PostgreSQL/Patroni, MinIO, etcd |
| LB (VM 212; 10.0.21.2) | RabbitMQ `rmq-lb` | HAProxy con puntos de acceso PostgreSQL |
| Bastión (VM 213; 10.0.21.3) | Sin nodo RabbitMQ adicional | Acceso administrativo; Vault/KES y etcd |

RabbitMQ 4.2.9 opera con tres nodos, 15 colas quorum declaradas, cifrado AMQP TLS en 5671 y usuarios de servicio diferenciados. Las notificaciones y facturas del prototipo son efectos persistentes simulados; no equivalen a integraciones reales con correo o con el SRI. Todos los servicios de negocio del prototipo utilizan un esquema PostgreSQL común `logi_t5`, como simplificación académica.

## Evidencia de pruebas

| Escenario | Resultado comprobado | Alcance de la conclusión |
| --- | --- | --- |
| Primer recorrido | 10 pedidos; 9 confirmados, 1 cancelado con liberación de cupo, 9 facturas y cero duplicados. | Flujo SAGA y compensación demostrados. |
| Interrupción del consumidor Notificaciones | 20 pedidos acumulados; 18 confirmados, 2 compensados; 20 pedidos distintos procesados por Notificaciones al recuperar el servicio. | Recuperación del consumidor; el ensayo incluyó una interrupción superior a 60 s. |
| Caída de RabbitMQ LB | 120 pedidos acumulados; 108 confirmados, 12 cancelados/compensados, 0 SAGA pendientes, 0 outbox pendientes y 0 facturas duplicadas, con `rmq-lb` detenido. Luego volvió a los tres miembros. | Disponibilidad con mayoría de dos nodos demostrada en el tamaño de muestra ensayado. |
| Mensaje inválido y DLQ | Un mensaje deliberadamente inválido terminó en `q.dlq.saga` y otro en `q.dlq.notificaciones`. La herramienta mostró `ALERTA: mensajes sin procesar en DLQ`. | Envío a DLQ y alerta comprobados; **no** demuestra aún los reintentos temporizados de 5/30/120 s. |
| Medición inicial del productor | 100 pedidos en 24,38 s: 4,10 pedidos/s. | Escritura individual demasiado costosa en laboratorio con CPU emulada. |
| Productor por lotes | 100 pedidos en 2,00 s: 49,90 pedidos/s. | **Solo generación puntual**, no tasa sostenida de procesamiento. |
| Carga sostenida | 15.000 pedidos generados en 622,27 s: 24,11 pedidos/s reales. | La generación no alcanzó 50 pedidos/s durante 5 minutos. La caída de consumidor y de nodo se ejecutó durante el escenario integrado. |
| Procesamiento posterior a la carga | 15.320 pedidos acumulados; en la última evidencia, 320 SAGA finalizadas, 15.000 no finales y 12.502 filas de outbox pendientes. | **No se acreditan** 15.000 SAGA completadas ni cero pérdidas para esta carga; la recuperación estaba pendiente. |

## Hallazgos técnicos y limitaciones

1. Los ACK de los consumidores se ejecutan después del commit PostgreSQL. La tabla `mensajes_procesados` deduplica por `(servicio, message_id)` dentro de la transacción que registra el efecto.
2. El relay utiliza confirmaciones RabbitMQ y marca `enviado_en` solo tras recibirlas. Ante interrupción puede reintentar mensajes; la idempotencia limita efectos repetidos, sin prometer procesamiento exactamente una vez de extremo a extremo.
3. En la carga de 15.000 pedidos se observaron errores `psycopg2.OperationalError: SSL SYSCALL error: EOF detected`. HAProxy registró pérdida temporal de su servidor de escritura y recuperación posterior; Patroni mantenía un líder `app-a` y réplica síncrona `app-b` (timeline 13) en la comprobación posterior.
4. La carga se ejecutó en cuatro VM Proxmox dentro de VMware, con CPU emulada (`kvm:0`) y límites de recursos. El productor se optimizó en lotes de 10, pero no alcanzó el objetivo sostenido del enunciado; el drenaje de eventos también quedó rezagado.
5. **Evidencias aún no cerradas:** ejecución y tiempos reales de los reintentos 5/30/120 s, prueba aislada de idempotencia por reentrega y finalización de las 15.000 SAGA generadas. Se documentan como pendientes, no como resultados satisfactorios.

## Capturas recomendadas para anexos

- `rabbitmqctl cluster_status`: tres nodos ejecutándose sin alarmas ni particiones.
- Consulta `sql/metrics.sql`: prueba de 120 pedidos durante la caída de LB.
- `scripts/alerta-dlq.sh`: dos DLQ con mensaje inválido y alerta visible.
- Salida del generador de 15.000 pedidos con tiempo y tasa real.
- Consulta de backlog y logs HAProxy/Patroni con los errores de infraestructura durante la carga.

No volver a ejecutar la generación grande para obtener capturas: aprovechar la salida `output/carga-15000.log` y los registros existentes. El resultado de la prueba debe citarse con su alcance y limitaciones reales.
