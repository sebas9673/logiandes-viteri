# Revisión Well-Architected preliminar

Para evaluar la arquitectura inicial de LogiAndes se consideran cinco aspectos: fiabilidad, seguridad, rendimiento, costos y operación.

La revisión identifica los principales riesgos de la propuesta, su impacto y las mejoras necesarias. Los riesgos se clasifican como altos (HRI) o medios (MRI) y se relacionan con las siguientes etapas del proyecto.

La Tarea 1 documenta los riesgos, las acciones y los criterios para comprobarlas. También identifica las decisiones abiertas sobre la integración con el WMS y los escenarios de carga habitual y pico para estimar costos. Para los riesgos sin una tarea confirmada, se propone trabajar en el Proyecto Final. Allí se completarían las definiciones pendientes y se realizarían las comprobaciones de integración, seguridad, carga, costos, restauración y reanudación de la facturación.

## Fiabilidad

| ID | Hallazgo | Clasificación justificada | Mejora | Tarea |
| --- | --- | --- | --- | --- |
| F-01 | Una instancia de aplicación atiende portal, pedidos y rastreo. | HRI. Su fallo interrumpe todos esos recorridos. | Incorporar redundancia y probar la pérdida de una instancia bajo tráfico. | Tarea 2 |
| F-02 | PostgreSQL en RDS Single-AZ carece de réplica de espera. | HRI. Un fallo puede detener las escrituras y prolongar la recuperación de pedidos. | Evaluar replicación y medir recuperación y pérdida de datos. | Tarea 3 |
| F-03 | El protocolo de integración con Oracle WMS local sigue por definir. El impacto en pedidos depende de cómo se diseñe esa integración. | HRI. Si el alta exige confirmación síncrona, una falla del WMS o del enlace podría impedir completar pedidos y sincronizar despachos. | Definir el contrato de integración y probar la pérdida del enlace y la reconciliación posterior. | Proyecto Final (propuesto) |

## Seguridad

| ID | Hallazgo | Clasificación justificada | Mejora | Tarea |
| --- | --- | --- | --- | --- |
| S-01 | En el caso actual se utilizan credenciales compartidas. | HRI. Impiden atribuir accesos a datos personales y dificultan investigar incidentes. | Asignar credenciales individuales, limitar privilegios y comprobar el registro del 100 % de los accesos auditables definidos. | Proyecto Final (propuesto) |

## Eficiencia del rendimiento

| ID | Hallazgo | Clasificación justificada | Mejora | Tarea |
| --- | --- | --- | --- | --- |
| P-01 | La línea base aún no se ha probado a 3× la carga habitual. | HRI. En temporada alta se puede incumplir el SLO de seguimiento de un servicio utilizado por 120 clientes. | Ejecutar la prueba a 3× y medir la proporción de `GET /track` con HTTP 2xx en menos de 300 ms, junto con p95, p99 y errores. | Proyecto Final (propuesto) |

## Optimización de costos

| ID | Hallazgo | Clasificación justificada | Mejora | Tarea |
| --- | --- | --- | --- | --- |
| C-01 | Falta validar la estimación mensual de la propuesta. | MRI. Los picos, el volumen de datos y el tráfico pueden elevar el gasto respecto de la proyección. | Estimar el costo total para carga habitual y pico. Contrastar con USD 8.000 mensuales y con la referencia de USD 6,50 por cada 1.000 envíos. | Proyecto Final (propuesto) |

## Excelencia operativa

| ID | Hallazgo | Clasificación justificada | Mejora | Tarea |
| --- | --- | --- | --- | --- |
| O-01 | Aún falta evidencia de la configuración de respaldos y de los ejercicios de restauración. | HRI. Se desconoce cuánto tardaría en recuperarse la operación y qué datos podrían perderse. | Documentar configuración y procedimientos. Ejecutar una restauración y registrar RTO/RPO observados y datos reconciliados. | Proyecto Final (propuesto) |
| O-02 | La propuesta usa un solo trabajador para consumir las solicitudes de facturación. | MRI. Si falla, se detienen las autorizaciones y se acumulan solicitudes mientras la cola retiene los mensajes. | Medir la antigüedad de los mensajes y probar la reanudación del consumo y la gestión de duplicados. | Proyecto Final (propuesto) |

## Actualización de Tarea 5 — integración asíncrona (10-12-2026)

La Tarea 5 no reemplaza el análisis inicial de arquitectura cloud, sino que agrega evidencia de una implementación académica local en cuatro máquinas Proxmox. El modelo de contenedores efectivamente desplegados se documenta en `docs/diagramas/workspace-tarea5.dsl`; los registros y límites de ensayo se resumen en `docs/tarea5/resultados-y-limitaciones.md`.

| ID | Pilar | Observación comprobada | Riesgo y acción pendiente |
| --- | --- | --- | --- |
| F-04 | Fiabilidad | RabbitMQ 4.2.9 con tres miembros quorum y TLS siguió procesando una prueba de 120 pedidos con el nodo LB detenido, y luego recuperó sus tres miembros. | Mantener pruebas de mayoría y recuperación, y vigilar las DLQ. Esta muestra no demuestra supervivencia para toda carga futura. |
| F-05 | Fiabilidad | El outbox y la SAGA finalizaron 320/320 pedidos en pruebas previas, pero no se completó el drenaje de la carga posterior de 15.000. | **HRI**: instrumentar backlog, tasa de drenaje, antigüedad de outbox y recuperación tras interrupciones. No afirmar cero pérdidas sin cierre de la carga. |
| P-02 | Rendimiento | El productor por lotes alcanzó 49,90 pedidos/s en 100 operaciones; la ejecución sostenida de 15.000 alcanzó 24,11 pedidos/s. | **HRI**: CPU emulada, commits/broker y PostgreSQL/HAProxy limitan el objetivo. Medir p95/p99, throughput end-to-end y escalar solo con evidencias. |
| O-03 | Operación | Mensaje inválido produjo entradas en DLQ de SAGA y Notificaciones con alarma visible. | Faltan mediciones de reintentos 5/30/120 s, procedimiento de reproceso DLQ y alerta automatizada persistente. |
| O-04 | Operación | Se observaron interrupciones HAProxy y excepciones PostgreSQL `SSL SYSCALL error: EOF detected`; la ruta de escritura se restableció. | **HRI**: investigar la causa del fallo del health check bajo carga; añadir monitoreo de timeline Patroni, WAL lag, conexiones y timeouts. |
| S-02 | Seguridad | AMQP está cifrado en 5671, sin listener 5672, y dispone de usuarios RabbitMQ diferenciados por servicio. | Revisar el acceso HTTP de administración, distribución Erlang sin TLS en red aislada y rotación de credenciales después de la práctica. |

**Limitación de alcance:** No se midió una integración real con el SRI ni envío real de correos; son simulaciones persistidas. Los siete procesos de negocio comparten el esquema PostgreSQL `logi_t5` para el laboratorio, por lo que no se demuestra aislamiento de datos por microservicio.
