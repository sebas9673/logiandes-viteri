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
