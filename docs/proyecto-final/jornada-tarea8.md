# Jornada de Tarea 8 · 18 de diciembre de 2026

## Carga y conciliación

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

### Tasas por etapa de la corrida final

Se agruparon los intentos de `pedidos.jsonl` por `inicio_utc` en intervalos UTC con inicio inclusivo y fin exclusivo. El primer marcador k6 de VUs se registró a las 22:46:09,822 UTC y la primera autenticación a las 22:46:09,075 UTC. Se usa 22:46:09 UTC como inicio aproximado, con precisión de un segundo, y las duraciones del perfil `habitual-3x`. La atribución corresponde al inicio del POST, aunque la respuesta llegue en la etapa siguiente.

| Etapa | Ventana UTC | Intentos | HTTP 201 | HTTP 201/s |
| --- | --- | ---: | ---: | ---: |
| Habitual inicial | 22:46:09–22:49:09 | 720 | 720 | 4,0000 |
| Subida | 22:49:09–22:49:39 | 242 | 242 | 8,0667 |
| Pico | 22:49:39–22:53:39 | 2.866 | 2.855 | 11,8958 |
| Descenso | 22:53:39–22:54:39 | 478 | 478 | 7,9667 |
| Habitual posterior | 22:54:39–22:57:39 | 719 | 719 | 3,9944 |

El recuento por etapas conserva los 5.014 HTTP 201 y los 11 errores del resumen. El segundo de incertidumbre afecta la asignación de solicitudes próximas a un cambio de etapa. El pico observado fue de 2.855 HTTP 201 en 240 s, frente a 12 solicitudes/s ofrecidas.

### p95 SQL y transiciones de réplicas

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

### Traza y logs del pedido 24816

Pedido anterior a la corrida final. Fecha SQL de creación **21:17:16,050 UTC** y de publicación Outbox **21:17:19,122 UTC** del 18/12. El contexto persistido permitió recuperar la traza exacta por ID. Tempo devolvió 20 spans: 10 consultas SQL, 5 transacciones y 5 consumos. Los spans de negocio recuperados corresponden a Notificaciones y Facturación. Loki devolvió 13 registros del mismo `trace_id`, de APP A y Kubernetes, incluido el registro de la API. La traza recuperada carece del span HTTP y de los spans de Relay, SAGA, Crédito y Despacho, por lo que la demostración de la traza completa del humo sigue pendiente. Los archivos exportados permanecen fuera de Git.

Los archivos `evidencia-24816-o-descenso-tempo.json` y `evidencia-24816-o-descenso-loki.json` contienen la consulta por ID y los logs proyectados a campos de correlación. Se archivaron en el directorio de la corrida final junto con `prometheus-historico.json` por tratarse de la misma jornada de recuperación. El pedido 24816 no forma parte de ese lote.

## Alertas SLO recibidas

Fuente operativa de solo lectura: logs del receptor `pf-slo-receiver` en `logi-observabilidad`. Los cuatro avisos tenían `test=false`. Hora de inicio común del evento **22:02:42,633 UTC**. Las columnas reflejan recepción por el webhook.

| Alerta | `firing` UTC | `resolved` UTC | Ventanas y factor |
| --- | --- | --- | --- |
| FastBurn | 22:03:18,868 | 22:08:39,393 | 5 min y 1 h, > 14,4× |
| SlowBurn | 22:03:20,042 | 22:34:09,316 | 30 min y 6 h, > 6× |

Los avisos acreditan el recorrido hasta el receptor y la entrega de resolución. Prometheus evalúa el presupuesto con las respuestas elegibles observadas por Saga, mientras que k6 cuenta los resultados vistos desde el WAF. Las reglas y sus ventanas quedan en [Prometheus](../../observability/prometheus/rules.yaml). [Runbook FastBurn](../../observability/runbooks/fast-burn.md) · [Runbook SlowBurn](../../observability/runbooks/slow-burn.md)

## Correspondencia entre laboratorio y Git

| Componente | Comprobación de solo lectura del 18/12/2026 |
| --- | --- |
| Linkerd | El emisor de identidad y el ancla de confianza consultados mostraron la misma vigencia: desde **2026-12-11 14:23:18 UTC** hasta **2027-12-11 14:23:38 UTC**. Las fechas corresponden al material de confianza consultado, no a cada certificado de workload. Mantener el material privado fuera de Git. Queda pendiente ensayar la renovación. |
| Collector | Una réplica Ready, límite de 192 MiB, y el SHA-256 del contenido de la ConfigMap activa coincide con [collector.yaml](../../observability/k8s/collector.yaml). La configuración versionada expone OTLP interno en 4318, OTLP con mTLS para VMs en 4319 y métricas SQL en 8889. La coincidencia valida la configuración activa, con ingestión y correlación extremo a extremo aún pendientes de evidencia. |
| Saga | Tres réplicas Ready en la consulta. La imagen contiene el commit `1e43e5fa35ec0dbbb77b612bd23edc4f146bfd46`. El contenedor ejecuta `python -m logiandes5`, usa pool 3–6 e informa al Collector interno por OTLP. Coincide con el [manifiesto de Saga](../../k8s/tarea7/saga.yaml) y el [renderizador](../../deployment/render-workloads.py). La lectura puntual no acredita transiciones de escalado durante la carga. |
| Tempo | Una réplica Ready y límite efectivo de **512 MiB**, ya reflejado en el [manifiesto](../../observability/k8s/telemetry.yaml). El aumento se aplicó tras un OOMKilled reportado en la jornada. Queda pendiente medir el margen sostenido de memoria bajo carga. |
