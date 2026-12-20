# Resultados del Proyecto Final

Evidencias esenciales exportadas. [Resumen k6 final del 18/12](evidencias/k6-final-20261218.json). El 19/12 se conservaron la [conciliación de los tres ensayos](evidencias/cierre-conciliacion-20261219.json), el [resumen PostgreSQL](evidencias/postgresql-resumen-20261219.json), los [eventos HAProxy de APP A](evidencias/haproxy-app-a-eventos-utc.txt) y la [traza y log del pedido 36107](evidencias/pedido-historico-correlacion-completa.json).

- [18 de diciembre: carga, escalado y alertas SLO](#18-de-diciembre-de-2026)
- [19 de diciembre: resiliencia, auditoría y evidencias](#19-de-diciembre-de-2026)

## 18 de diciembre de 2026

### Carga y conciliación

Fuentes locales en `Documents/LogiAndes-T8-Evidencias/06-Escalabilidad/<RUN_ID>/`. Los conteos y el p95 específico de pedidos provienen de `resumen.json`. El desglose HTTP se contrastó con `pedidos.jsonl` y los efectos de negocio con `conciliacion-sql.csv`, generado mediante [la consulta de solo lectura](../../chaos/reconcile.sql). Se conservan los originales fuera de Git.

| Métrica | `T8-3X-20261218165717` (interrumpida) | `T8-VALIDACION-20261218173712` | `T8-FINAL-20261218174607` |
| --- | ---: | ---: | ---: |
| Solicitudes de pedidos | 2.165 | 1.199 | 5.025 |
| Solicitudes de autenticación | 45 | 15 | 73 |
| Solicitudes HTTP totales | 2.210 | 1.214 | 5.098 |
| Pedidos HTTP 201 | 1.978 | 1.199 | 5.014 |
| HTTP 429 | 0 | 0 | 0 |
| HTTP 500 / 503 / 504 | 6 / 154 / 18 | 0 / 0 / 0 | 3 / 3 / 5 |
| Sin respuesta HTTP | 9 | 0 | 0 |
| Errores de pedidos | 187 (8,64 %) | 0 (0 %) | 11 (0,22 %) |
| p95 de pedidos | 1.529,96 ms | 89,80 ms | 187,16 ms |
| Iteraciones descartadas | 50 | 0 | 14 |
| Pedidos persistidos y confirmados | 1.984 | 1.199 | 5.014 |
| SAGA confirmadas | 1.984 | 1.199 | 5.014 |
| Facturas / notificaciones de confirmación | 1.984 / 1.984 | 1.199 / 1.199 | 5.014 / 5.014 |
| Clientes con pedido duplicado / facturas duplicadas / notificaciones duplicadas | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| Registros Outbox pendientes | 0 | 0 | 0 |

Cada HTTP 201 coincidió por cliente e ID con una fila SQL. En la primera corrida, cinco pedidos adicionales quedaron confirmados tras intentos sin respuesta HTTP y uno quedó sin intento en la bitácora. En los dos lotes posteriores hubo correspondencia completa entre los pedidos confirmados en SQL y los HTTP 201. El desglose describe lo observado desde el cliente. Los tres HTTP 503 del lote final requieren diagnóstico por separado para atribuirles una causa.

| Umbral de k6 | Primera corrida | Validación | Final |
| --- | --- | --- | --- |
| Checks de pedidos ≥ 99,9 % | Incumplido (91,36 %) | Cumplido (100 %) | Incumplido (99,78 %) |
| p95 de pedidos ≤ 400 ms | Incumplido | Cumplido | Cumplido |
| Iteraciones descartadas = 0 | Incumplido | Cumplido | Incumplido |
| Errores de autenticación = 0 | Cumplido | Cumplido | Cumplido |

La corrida final redujo los errores y el p95 frente a la primera. Solo el perfil corto de validación cumplió los cuatro umbrales. Las ventanas y la forma de carga son distintas. Las tasas efectivas del ensayo completo se registran en [FinOps](finops.md). Permanece pendiente una comparación con ventanas equivalentes y series de réplicas y recursos alineadas con la carga.

#### Tasas por etapa de la corrida final

Se agruparon los intentos de `pedidos.jsonl` por `inicio_utc` en intervalos UTC con inicio inclusivo y fin exclusivo. El primer marcador k6 de VUs se registró a las 22:46:09,822 UTC y la primera autenticación a las 22:46:09,075 UTC. Se usa 22:46:09 UTC como inicio aproximado, con precisión de un segundo, y las duraciones del perfil `habitual-3x`. La atribución corresponde al inicio del POST, aunque la respuesta llegue en la etapa siguiente.

| Etapa | Ventana UTC | Intentos | HTTP 201 | HTTP 201/s |
| --- | --- | ---: | ---: | ---: |
| Habitual inicial | 22:46:09–22:49:09 | 720 | 720 | 4,0000 |
| Subida | 22:49:09–22:49:39 | 242 | 242 | 8,0667 |
| Pico | 22:49:39–22:53:39 | 2.866 | 2.855 | 11,8958 |
| Descenso | 22:53:39–22:54:39 | 478 | 478 | 7,9667 |
| Habitual posterior | 22:54:39–22:57:39 | 719 | 719 | 3,9944 |

El recuento por etapas conserva los 5.014 HTTP 201 y los 11 errores del resumen. El segundo de incertidumbre afecta la asignación de solicitudes próximas a un cambio de etapa. El pico observado fue de 2.855 HTTP 201 en 240 s, frente a 12 solicitudes/s ofrecidas.

#### p95 SQL y transiciones de réplicas

Se exportó `prometheus-historico.json` en el directorio existente del lote final. La ventana de 690 s terminó a las 22:57:39 UTC. `pf-sql` registró 46 scrapes con `up=1` en todos los observados y sin reinicios de contador detectados por familia. Esta cobertura corresponde al scrape del Collector. La métrica agrupa toda la actividad instrumentada de esa ventana, sin aislamiento por `RUN_ID`. Todos los p95 estimados quedaron por debajo del objetivo de 50 ms con más de 100 muestras estimadas por familia.

| Consulta | Muestras estimadas | p95 estimado |
| --- | ---: | ---: |
| INSERT mensajes_procesados | 69.204 | 21,31 ms |
| INSERT outbox | 30.210 | 4,95 ms |
| INSERT reservas_cupo | 5.054 | 4,84 ms |
| SELECT pedidos | 10.114 | 4,86 ms |
| INSERT asignaciones | 5.060 | 4,83 ms |
| INSERT saga_transiciones | 15.188 | 4,82 ms |
| SELECT sagas | 15.188 | 4,85 ms |
| UPDATE pedidos | 5.062 | 4,84 ms |
| UPDATE sagas | 15.188 | 4,82 ms |
| SELECT outbox | 13.403 | 6,81 ms |
| UPDATE outbox | 30.341 | 4,91 ms |
| INSERT pedidos | 4.908 | 20,69 ms |
| INSERT sagas | 4.908 | 8,20 ms |
| INSERT facturas | 4.870 | 15,29 ms |
| INSERT notificaciones | 19.236 | 9,56 ms |
| INSERT rastreo_eventos | 14.734 | 11,29 ms |

Consultas ejecutadas a las **22:57:39 UTC** del 18/12. `increase` extrapola incrementos y puede producir fracciones. La tabla redondea el número de muestras. `histogram_quantile` estima la latencia de `cursor.execute` observada por la aplicación, convertida de segundos a ms.

```promql
sum by (logiandes_db_query) (increase(logiandes_sql_duration_seconds_count{job="pf-sql"}[690s]))
histogram_quantile(0.95, sum by (le, logiandes_db_query) (increase(logiandes_sql_duration_seconds_bucket{job="pf-sql"}[690s])))
```

Para réplicas se evaluaron ambas series cada 15 s, de 22:45:54 a 23:12:39 UTC, filtrando muestras de más de 45 s. Hubo 108 puntos por serie y el target estuvo disponible en todos los puntos evaluados.

| Deployment | Escalado deseado y disponibilidad | Retorno final observado |
| --- | --- | --- |
| Saga | 2→3 deseadas y disponibles a las 22:50:54 | No se observó 3→2. Consulta extendida con muestras válidas hasta 23:21:39 UTC, aún en 3. |
| Facturación | 0→1→0, luego ciclos 0→2→0. Disponibles oscilaron incluso con 2 deseadas. | 0 deseadas y disponibles a las 22:58:39. |
| Notificaciones | 0→2→0→2 deseadas. Disponibles tuvieron caídas transitorias. | 0 deseadas y disponibles a las 22:59:09. |
| Rastreo | 1→2 deseadas a las 22:50:39 y 2 disponibles a las 22:50:54. | 1 deseada y disponible a las 22:58:54. |

Las horas son las primeras muestras de cada estado reportado, no el instante exacto de reacción.

```promql
kube_deployment_spec_replicas{job="pf-replicas",namespace="logiandes",deployment=~"saga|worker-(facturacion|rastreo|notificaciones)"}
kube_deployment_status_replicas_available{job="pf-replicas",namespace="logiandes",deployment=~"saga|worker-(facturacion|rastreo|notificaciones)"}
```

#### Traza y logs del pedido 24816

Pedido anterior a la corrida final. Fecha SQL de creación **21:17:16,050 UTC** y de publicación Outbox **21:17:19,122 UTC** del 18/12. El contexto persistido permitió recuperar la traza exacta por ID. Tempo devolvió 20 spans: 10 consultas SQL, 5 transacciones y 5 consumos. Los spans de negocio recuperados corresponden a Notificaciones y Facturación. Loki devolvió 13 registros del mismo `trace_id`, de APP A y Kubernetes, incluido el registro de la API. La traza recuperada carece del span HTTP y de los spans de Relay, SAGA, Crédito y Despacho, por lo que la demostración de la traza completa del humo sigue pendiente. Los archivos exportados permanecen fuera de Git.

Los archivos `evidencia-24816-o-descenso-tempo.json` y `evidencia-24816-o-descenso-loki.json` contienen la consulta por ID y los logs proyectados a campos de correlación. Se archivaron en el directorio de la corrida final junto con `prometheus-historico.json` por tratarse de la misma jornada de recuperación. El pedido 24816 no forma parte de ese lote.

### Alertas SLO recibidas

Fuente operativa de solo lectura: logs del receptor `pf-slo-receiver` en `logi-observabilidad`. Los cuatro avisos tenían `test=false`. Hora de inicio común del evento **22:02:42,633 UTC**. Las columnas reflejan recepción por el webhook.

| Alerta | `firing` UTC | `resolved` UTC | Ventanas y factor |
| --- | --- | --- | --- |
| FastBurn | 22:03:18,868 | 22:08:39,393 | 5 min y 1 h, > 14,4× |
| SlowBurn | 22:03:20,042 | 22:34:09,316 | 30 min y 6 h, > 6× |

Los avisos acreditan el recorrido hasta el receptor y la entrega de resolución. Prometheus evalúa el presupuesto con las respuestas elegibles observadas por Saga, mientras que k6 cuenta los resultados vistos desde el WAF. Las reglas y sus ventanas quedan en [Prometheus](../../observability/prometheus/rules.yaml). [Runbook FastBurn](../../observability/runbooks/fast-burn.md) · [Runbook SlowBurn](../../observability/runbooks/slow-burn.md)

### Correspondencia entre laboratorio y Git

| Componente | Comprobación de solo lectura del 18/12/2026 |
| --- | --- |
| Linkerd | El emisor de identidad y el ancla de confianza consultados mostraron la misma vigencia: desde **2026-12-11 14:23:18 UTC** hasta **2027-12-11 14:23:38 UTC**. Las fechas corresponden al material de confianza consultado, no a cada certificado de workload. Mantener el material privado fuera de Git. Queda pendiente ensayar la renovación. |
| Collector | Una réplica Ready, límite de 192 MiB, y el SHA-256 del contenido de la ConfigMap activa coincide con [collector.yaml](../../observability/k8s/collector.yaml). La configuración versionada expone OTLP interno en 4318, OTLP con mTLS para VMs en 4319 y métricas SQL en 8889. La coincidencia valida la configuración activa, con ingestión y correlación extremo a extremo aún pendientes de evidencia. |
| Saga | Tres réplicas Ready en la consulta. La imagen contiene el commit `1e43e5fa35ec0dbbb77b612bd23edc4f146bfd46`. El contenedor ejecuta `python -m logiandes5`, usa pool 3–6 e informa al Collector interno por OTLP. Coincide con el [manifiesto de Saga](../../k8s/tarea7/saga.yaml) y el [renderizador](../../deployment/render-workloads.py). La lectura puntual no acredita transiciones de escalado durante la carga. |
| Tempo | Una réplica Ready y límite efectivo de **512 MiB**, ya reflejado en el [manifiesto](../../observability/k8s/telemetry.yaml). El aumento se aplicó tras un OOMKilled reportado en la jornada. Queda pendiente medir el margen sostenido de memoria bajo carga. |

## 19 de diciembre de 2026

La auditoría se hizo por SSH en las cinco VMs con verificación de host y comprobaciones de solo lectura. Los originales y las exportaciones quedan en `Documents/LogiAndes-T8-Evidencias`.

### Tres ensayos del Proyecto Final

| Lote | Resultado de cliente | Conciliación y desviaciones |
| --- | --- | --- |
| `T8-CAOS-FACT-20261219095609` | 1.441 HTTP 201, p95 28,08 ms, cero errores y descartes | 1.441 pedidos confirmados, con una factura y una notificación por pedido. Cero duplicados y cero Outbox pendientes. Facturación osciló entre 0 y 2 réplicas disponibles; la cola llegó a 80 mensajes listos. La serie por sí sola no acredita reentrega del mismo `message_id`. |
| `T8-CAOS-APPA-20261219104641` | 1.440 HTTP 201, p95 28,57 ms, cero errores y descartes | 1.440 pedidos confirmados, con una factura y una notificación por pedido. Cero duplicados y cero Outbox pendientes. El monitor HTTP independiente registró 174 HTTP 200 de APP A, 243 de APP B y un 000. HAProxy registró DOWN a las 15:49:28 y UP a las 15:50:39 UTC (71 s entre eventos, resolución de 1 s). El scrape RabbitMQ de APP A cayó y los de APP B y LB siguieron disponibles. |
| `t8-pg-final-20261219` | 581 intentos, 573 ACK, 8 errores, cero ACK perdidos. p95 de ACK exitosos 4,001 ms | Primer error a las 16:11:29,265264 UTC y primer ACK recuperado a las 16:11:34,529579 UTC. Entre ambos transcurrieron **5,264315 s**. El marcador manual fue posterior a ese ACK y el script calculó **0,034 s** hasta el ACK siguiente. Ese valor refleja la demora desde el marcador tardío. RPO temporal aproximado de 0 s dentro del ensayo, con cero ACK perdidos. |

Los HTTP 201 coincidieron por cliente e ID con los CSV SQL y no quedaron pedidos persistidos fuera de las bitácoras de esos dos lotes. La ejecución PostgreSQL se hizo en modo síncrono y contó 1 `AdminShutdown`, 5 `OperationalError` y 2 `ConnectionTimeout`. El objetivo documentado para pedidos es RTO ≤ 30 min y RPO ≤ 1 min. El intervalo de 5,264315 s describe lo visto por el cliente desde el primer error. El instante exacto de inicio del fallo requiere un evento independiente. [Objetivos de recuperación](../adr/0004-modo-de-replicacion.md)

Cada directorio contiene `telemetria-20261219.json`, con series a 15 s, hasta tres trazas consultadas por ventana y una muestra de hasta 1.000 registros Loki con campos acotados. Facturación y APP A tienen tres trazas cada una y alcanzaron el límite de Loki. PostgreSQL tiene 261 registros Loki y ninguna traza de pedido recuperada en su ventana. El generador SQL es independiente del flujo de pedidos. Ausencia de serie de alertas activas en estas consultas no acredita ausencia de errores en otras fuentes. La carpeta de APP A incluye `haproxy-app-a-eventos-utc.txt` y el directorio de evidencias contiene `cierre-conciliacion-20261219.json`.

### Auditoría operativa y riesgos para la demo

| Estado | Comprobación | Evidencia o acción |
| --- | --- | --- |
| PASS | Acceso y relojes | Las cinco VMs respondieron por SSH con comprobación de host. Informaron NTP sincronizado. APP A tenía 1,4 GiB libres en raíz (83 % usado) y K3s 844 MiB de RAM disponible. Vigilar ambos márgenes durante la grabación. |
| FAIL | SSH en K3s | La configuración efectiva mostrada por `sshd -T` permite root sin contraseña; las otras cuatro VMs mostraron `PermitRootLogin no`. En las cinco se observaron contraseña y teclado interactivo deshabilitados. Revisar separadamente antes de afirmar el mismo endurecimiento en todo el laboratorio. |
| PASS | PostgreSQL, etcd y HAProxy | Ambos Patroni mostraron APP A Leader, APP B Sync Standby con lag 0 y timeline 26. etcd respondió en tres miembros con el mismo índice aplicado y el bastión como líder. HAProxy activo, configuración válida y HTTP de salud accesible. |
| PASS | RabbitMQ y DLQ histórica | Ping exitoso en tres nodos, tres scrapes activos al cierre. Durante los tres ensayos se observaron 9.529 mensajes listos en DLQ de SAGA, 27 de Crédito, 1 de Notificaciones y 1 de Rastreo, sin crecimiento observado en esas ventanas. Facturación y Despacho registraron 0. Conservar sin purgar. |
| PASS | Vault y MinIO | Vault inicializado y desellado 1/1, con KES activo. MinIO A/B devolvieron HTTP 200 en readiness con CA confiable. KES presentó cadena y SAN válidos y exigió certificado cliente. |
| PASS | Catálogos de respaldo | pgBackRest habitual devolvió stanza `logiandes` con código 0. El respaldo aislado de APP A usa `repo2` S3 en la configuración privada `/opt/logiandes/pgbackrest-minio.conf`. Desde MinIO se listaron `backup.info` y los dos FULL. Se leyeron los 244.448 bytes de `backup.manifest` del FULL restaurado `20261207-013249F` y se comprobó que la copia tiene el mismo SHA-256. |
| PENDIENTE | Nueva verificación completa del respaldo | La lectura y el cotejo de manifiestos comprueban acceso actual al artefacto. El intento de `pgbackrest info` para esa configuración desde el contenedor por stdin no produjo JSON. La verificación completa y restauración ya observadas corresponden al ensayo aislado histórico. [Registro histórico](../../storage/EVIDENCIAS.md) |
| PASS | K3s, WAF, Keycloak, Linkerd | Nodo Ready y API `/readyz` OK. WAF HTTPS saludable. Discovery OIDC y JWKS devolvieron HTTP 200. Deployments de Linkerd disponibles y argumento de emisión de 168 h confirmado. |
| PASS | HPA, KEDA y Collector | Saga tenía 2 réplicas disponibles y métricas CPU/RPS. Los tres ScaledObjects mostraron Ready; Facturación y Notificaciones estaban inactivos en 0 y Rastreo en 1. El Collector tenía EndpointSlice y métricas SQL. Los HPA de workers en 0 mostraron objetivo externo desconocido en esa instantánea. |
| PASS | Acceso privado observado al Collector | APP A y APP B completaron mTLS a 10.0.21.12:30419 y obtuvieron HTTP 405 ante GET en el endpoint de trazas. Desde LB se rechazó la conexión TCP. La prueba negativa cubre ese origen concreto. |
| PASS | Servicios de observabilidad | Prometheus, Grafana, Loki, Tempo, Alertmanager y el receptor SLO respondieron a sus endpoints de salud. Se exportó evidencia histórica de las tres ventanas. |
| PENDIENTE | Paneles sin datos | La consulta instantánea de errores HTTP de Saga devolvió vector vacío y los filtros WAF 403/429 no devolvieron series en su ventana de 5 min. Esto puede corresponder a ausencia de series o de coincidencias. SQL, disponibilidad y colas sí devolvieron datos. Para el video usar el rango histórico y explicar paneles vacíos. La disponibilidad interna de pedidos de 24 h fue 97,17 % en la consulta, por debajo de 99,9 %. |
| PASS | Trazas históricas de un solo pedido | Pedidos 36238 (APP A) y 34754 (Facturación), ambos HTTP 201, confirmados por cliente e ID en SQL. Cada traza de Tempo contiene 92 spans, con HTTP, transacción, Outbox, publicación y los seis roles de negocio. Se verificaron cola, evento, resultado `processed` e ID para cada rol. |
| PASS | Correlación Tempo, Loki y SQL | Pedido histórico **36107** de la caída de APP A, confirmado en HTTP 201 y SQL. La traza tiene 92 spans con los seis roles. Loki devolvió un registro de la API cuyo `trace_id` y `span_id` coinciden con el span `POST /api/pedidos`. Se conservó el conjunto en `pedido-historico-correlacion-completa.json`. |
| BLOQUEADO | Humo nuevo autorizado | La protección del script encontró un intento previo del 18/12 (pedido 24816) y salió antes del POST. Se conservó el registro previo. La revisión automática rechazó ejecutar con un directorio distinto al considerar que podía permitir un pedido adicional. |
| PASS | Acceso gráfico por túnel | Desde Windows se probaron con HTTP 200 Grafana `/login`, Prometheus `/query`, Alertmanager `/` y readiness de Tempo y Loki. El inicio de sesión interactivo de Grafana queda a cargo del operador. |

### Certificados públicos observados

Fechas UTC. Verificación con CA y SAN donde se pudo. Keycloak del laboratorio expone HTTP y el JWKS interno también es HTTP.

| Endpoint | Vigencia | SAN y confianza |
| --- | --- | --- |
| WAF | 11/12/2026 19:23:46 → 10/01/2027 19:23:46 | IP 192.168.204.22. Certificado autofirmado, huella igual al certificado público de `waf-tls`. HTTPS 200 con esa confianza explícita. |
| Linkerd, emisor y ancla | 11/12/2026 14:23:18 → 11/12/2027 14:23:38 | Las piezas públicas consultadas carecen de extensión SAN. La verificación del emisor con el ancla pasó. La duración de emisión del controlador es 168 h. |
| Linkerd, proxies activos | 19/12/2026 14:47:26–30 → 26/12/2026 14:48:06–10 | Ocho certificados verificados contra el ancla, incluidos ambos Saga, WAF, Rastreo, Prometheus y tres del plano de control. El SAN DNS coincide con el ServiceAccount y namespace de cada pod. Se exportaron las fechas y SAN de los proxies regulares y nativos. [Comprobación de identidad Linkerd](https://linkerd.io/docs/reference/cli/identity/index.html) |
| Vault | 06/12/2026 02:17:04 → 05/01/2027 02:17:04 | IP 10.0.21.3 y DNS `logi-bastion`, CA de laboratorio verificada. |
| KES | 06/12/2026 23:17:32 → 05/01/2027 23:17:32 | IP 10.0.21.3 y DNS `logi-kes`, CA de laboratorio verificada; rechazo esperado sin certificado cliente. |
| MinIO A/B | 06/12/2026 01:07:20/25 → 05/01/2027 01:07:20/25 | IP 10.0.21.10/11 y DNS `logi-app-a`/`logi-app-b`, CA de laboratorio verificada. |
| RabbitMQ A/B/LB | 09/12/2026 21:04:15/21/27 → 09/12/2027 21:04:15/21/27 | DNS `rmq-a`/`rmq-b`/`rmq-lb` e IP 10.0.21.10/11/2. CA RabbitMQ verificada. |
| Collector | 17/12/2026 22:05:21 → 31/12/2026 22:05:21 | IP 10.0.21.12 y DNS `logi-k8s`. APP A/B verificaron el servidor con la CA de laboratorio. Ambos certificados de cliente tienen las mismas fechas y su cadena verificó para el uso SSL cliente. |
| API de K3s | 11/12/2026 01:18:22 → 11/12/2027 01:18:22 | CA de servidor K3s verificada contra loopback. El SAN incluye `logi-k8s`, los DNS del Service y las IP 127.0.0.1 y 192.168.204.22. |
| PostgreSQL por HAProxy, escritura y lectura | 03/12/2026 17:56:06/12 → 03/12/2027 17:56:06/12 | 5432 presentó `logi-app-a` con SAN IP 10.0.21.10. 5433 presentó `logi-app-b` con SAN IP 10.0.21.11. `psql` rechazó ambos con `sslmode=verify-full`. El almacén comprobado no confía en sus certificados autofirmados y ningún SAN cubre 10.0.21.2. TLS siguió activo. |
