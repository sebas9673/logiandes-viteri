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

## Actualización de Tarea 6 — seguridad Zero Trust (12-12-2026)

| ID | Pilar | Observación comprobada | Riesgo y acción pendiente |
| --- | --- | --- | --- |
| S-03 | Seguridad | Linkerd permitió Saga → Facturación con HTTP 200 y denegó con HTTP 403 a Notificaciones y a un pod sin proxy. El GET protegido de Saga devolvió 401 sin token, 403 con un JWT real sin rol autorizado y 200 con `despachador`. | Mantener el alcance explícito de `logi-m2m`, usar HTTPS de confianza para Keycloak y definir permisos por operación antes de producción. |
| S-04 | Seguridad | OWASP CRS PL1 bloqueó las sondas SQLi y XSS con HTTP 403. | Validar el ajuste de falsos positivos de la regla 920350 y reemplazar el certificado autofirmado para producción. |
| P-03 | Rendimiento | En 30,4326 s, el perfil reducido recibió 380 solicitudes: 93 HTTP 200, 285 HTTP 429, una HTTP 500 y una HTTP 504. El rendimiento fue 12,4866 solicitudes/s y el p95 fue 1,8009 s. | La meta de 200 solicitudes/s durante 30 s sigue sin demostrarse. Investigar los dos errores bajo carga en un entorno con capacidad adecuada. |
| F-06 | Fiabilidad | K3s sufrió interrupciones en la VM de Proxmox anidada sin KVM. | El nodo único sigue siendo un punto de fallo. Falta demostrar resiliencia del clúster. |
| O-05 | Excelencia operativa | El registro de auditoría del WAF permitió identificar las reglas de las sondas bloqueadas. | Centralizar auditoría y definir retención y monitoreo. |

[Resultados y limitaciones](tarea6/resultados-pruebas.md) · [Modelo STRIDE](tarea6/modelo-stride.md)

## Actualización de Tarea 7 — escalado automático (16-12-2026)

| ID | Pilar | Observación comprobada | Riesgo y acción pendiente |
| --- | --- | --- | --- |
| P-04 | Eficiencia del rendimiento | Saga registró p95 de pedidos de 35,25 ms en rampa y 21,92 ms en pico. El HPA pasó de 2 a 3 réplicas en ambas pruebas, con retorno a 2 en rampa. La sostenida final completó 20 minutos con 4.801 pedidos HTTP 201 y p95 de pedidos de 21,5898 ms. Registró 4.876 solicitudes HTTP en total, incluidas 75 de autenticación, con 0 % de errores HTTP. | Comparar antes/después con el mismo perfil. Relacionar el consumo de recursos y la longitud de colas con el RPS efectivo. |
| F-07 | Fiabilidad | K3s sigue en una sola VM. Un incidente de VMware con la VM que aloja Proxmox interrumpió la primera prueba sostenida. La corrida final se completó. | La causa exacta de la caída se desconoce. Las réplicas comparten el nodo y la pérdida del nodo sigue siendo un riesgo. |
| O-06 | Excelencia operativa | Facturación y Notificaciones mostraron 0→2→0 con KEDA. | Validar Rastreo y las sondas AMQP. Conservar capturas sincronizadas de réplicas, CPU, memoria, errores y colas para medir la reacción. |

[Resultados y evidencias de Tarea 7](tarea7/resultados.md)
