# LogiAndes — Proyecto Final de Arquitectura de Soluciones en Nube

Ramiro Sebastián Viteri Tobar Subia · UDLA · MASC0003-S4-Tarea2. [Índice documental](docs/proyecto-final/README.md) · [Tabla 3 de la rúbrica](docs/proyecto-final/rubrica.md)

## Arquitectura del laboratorio

Cinco VMs sobre un único host Proxmox con KVM. K3s también opera en un solo nodo. Las redes privadas de aplicación son `vmbr11` y `vmbr12`. `vmbr21` conecta el plano de datos y `vmbr0` da acceso a la red del laboratorio.

| VM | Rol |
| --- | --- |
| 210 · APP A | HTTP, PostgreSQL/Patroni, etcd, RabbitMQ, MinIO y procesos Docker de relay, SAGA, Crédito y Despacho. |
| 211 · APP B | HTTP, PostgreSQL/Patroni, etcd, RabbitMQ, MinIO y construcción de imágenes Docker. Último primario PostgreSQL comprobado. |
| 212 · LB | HAProxy para HTTP y PostgreSQL, y tercer nodo RabbitMQ. |
| 213 · Bastión | Acceso SSH, etcd, Vault y KES. |
| 214 · K3s | Linkerd, Keycloak, WAF, Saga, consumidores de Facturación, Rastreo y Notificaciones, y observabilidad. Redes `vmbr0` y `vmbr21`. |

El WAF envía pedidos autenticados a Saga. PostgreSQL persiste pedido, SAGA y Outbox en una transacción. El relay publica en RabbitMQ y los consumidores completan los efectos de negocio. [Diagrama C4 de contexto, contenedores y despliegue](docs/diagramas/workspace-proyecto-final.dsl) · [Decisiones](docs/adr/README.md) · [Well-Architected](docs/proyecto-final/well-architected.md)

## Resultados comprobados

| Corrida del 18/12/2026 | HTTP 201 | Errores de pedidos | p95 de pedidos | Iteraciones descartadas |
| --- | ---: | ---: | ---: | ---: |
| 3× interrumpida | 1.978 | 187 | 1.529,96 ms | 50 |
| Validación corta | 1.199 | 0 | 89,80 ms | 0 |
| Final 3× | 5.014 | 11 | 187,16 ms | 14 |

El lote final concilió 5.014 pedidos y SAGA confirmados, con una factura y una notificación por pedido, cero duplicados y cero Outbox pendientes. El pico entregó 11,8958 HTTP 201/s frente a 3,9972/s en carga habitual. **La prueba 3× incumplió los umbrales de éxito y descartes.** FastBurn y SlowBurn enviaron avisos reales de activación y resolución. [Carga, conciliación, alertas y evidencias](docs/proyecto-final/jornada-tarea8.md) · [Costos de referencia y costos pendientes](docs/proyecto-final/finops.md)

## Instalación, pruebas y operación

1. Inventariar las cinco VMs, accesos, redes, almacenamiento y secretos. Elegir la ruta IaC de adopción o reconstrucción de VM 214 según el entorno. [Infraestructura](infra/envs/dev/) · [Despliegue y reversión](deployment/README.md)
2. Verificar PostgreSQL, RabbitMQ y MinIO con Vault/KES, preparar la imagen en APP B e importarla en containerd de K3s. Continuar con el orden de Linkerd, Keycloak, WAF, APIs, observabilidad y escalado. [Procedimiento por VM](deployment/procedimiento-por-vm.md) · [Escalado](scaling/README.md)
3. Ejecutar el humo funcional y conciliar por `RUN_ID` en una ventana autorizada. Los ensayos de caída tienen prerrequisitos y secuencia de recuperación propia. [Pruebas y conciliación](chaos/README.md) · [Perfiles k6](load/README.md)
4. Consultar métricas, trazas y logs por `trace_id`. Para alertas de presupuesto, usar el runbook y conservar la evidencia de activación y resolución. [Observabilidad](observability/README.md) · [Tablero Grafana](observability/grafana/dashboard.json)

## Antecedentes de las Tareas 1–7

| Tarea | Registro y evidencias |
| --- | --- |
| 1 · Arquitectura | [Diseño original](docs/arquitectura.md) · [Revisión Well-Architected histórica](docs/revision-well-architected.md) |
| 2 · IaC y alta disponibilidad | [Registro](docs/registro-tarea2.md) · [Anexo](docs/evidencias-verificacion-tarea2.md) · [CSV inicial](docs/ha-evidence.csv) · [CSV sincronizado](docs/failover-20261128-015037.csv) |
| 3 · PostgreSQL y PITR | [Registro técnico](docs/registro-tarea3.md) · [Evidencias](data/evidencias/README.md) |
| 4 · Almacenamiento seguro | [Procedimientos](storage/README.md) · [Evidencias](storage/EVIDENCIAS.md) |
| 5 · RabbitMQ y SAGA | [Resultados](docs/tarea5/resultados-y-limitaciones.md) · [Catálogo de eventos](docs/tarea5/catalogo-eventos.md) |
| 6 · Zero Trust | [Resultados](docs/tarea6/resultados-pruebas.md) · [C4 de Tarea 6](docs/diagramas/workspace-tarea6.dsl) |
| 7 · Escalado | [Resultados](docs/tarea7/resultados.md) · [Evidencias](docs/tarea7/evidencias/README.md) |
