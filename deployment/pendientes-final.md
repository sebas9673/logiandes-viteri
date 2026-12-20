# Pendientes operativos del Proyecto Final

## 1. Caída de APP A con pedidos autenticados

Procedimiento histórico del ensayo del 19/12. Para repetirlo, confirmar que APP B es el primario de PostgreSQL mediante HAProxy, que perder APP A no rompe los quórums de etcd y RabbitMQ, y que los backends de aplicación y el acceso de recuperación funcionan. Registrar roles reales: el relay y los consumidores de Saga, Crédito y Despacho pueden residir en APP A. En ese caso, los HTTP 201 durante la caída solo acreditan aceptación durable y el procesamiento puede esperar hasta que se recuperen los roles. Abortarlo si APP A resulta indispensable para la escritura o para el acceso al laboratorio. Al cierre del 19/12 APP A es el líder; esta repetición queda bloqueada con esos roles. [Evidencia](../docs/proyecto-final/resultados.md#19-de-diciembre-de-2026)

Desde un equipo cliente con CA WAF válida, `WAF_URL`, `SSL_CERT_FILE` y `LOGI_CLIENT_SECRET` privado, capturar métricas y ejecutar la rampa existente. Usar el mismo `RUN_ID` en todas las terminales.

```bash
set -o pipefail
umask 077
export RUN_ID=$(date -u +%Y%m%dT%H%M%SZ)
EVIDENCE="$HOME/logiandes-chaos/$RUN_ID"
mkdir -p "$EVIDENCE"
python3 docs/scripts/monitor-failover.py mark > "$EVIDENCE/eventos.csv"
RECORD_ORDERS=1 PERFIL=rampa k6 run --log-format raw \
  --console-output "$EVIDENCE/pedidos.jsonl" \
  --summary-export "$EVIDENCE/k6-resumen.json" tests/tarea7/pedidos.js
```

En otra terminal capturar muestras con `tests/tarea7/capturar.sh`. Su diagnóstico SSH a APP A puede quedar temporalmente sin datos durante la caída. Usar el panel multiorigen de RabbitMQ para verificar APP B y LB. Reservar los dos primeros minutos como línea base e intervenir solo si ya hubo HTTP 201. Desde la consola Proxmox autorizada, usar el procedimiento de [caída de nodo](../chaos/README.md#1-caída-de-nodo-de-aplicación), confirmar apagado real y registrar la hora UTC en el cliente. Recuperar APP A mientras continúa la misma corrida para dejar al menos un minuto de tráfico posterior. Comprobar quórums, relay y consumidores, y esperar el drenaje antes de conciliar.

```bash
python3 docs/scripts/monitor-failover.py mark fallo_confirmado >> "$EVIDENCE/eventos.csv"
```

Al recuperar APP A, registrar `app_a_recuperada` con el mismo comando. Después del drenaje, conciliar con acceso PostgreSQL de solo lectura y credenciales protegidas fuera de Git:

```bash
FALLO_CONFIRMADO_UTC=$(awk -F, '$2 == "fallo_confirmado" {print $1}' "$EVIDENCE/eventos.csv")
psql -X -w --csv -P footer=off -v run_id="$RUN_ID" \
  -f chaos/reconcile.sql > "$EVIDENCE/pedidos.csv"
python3 chaos/reconcile-http.py --run-id "$RUN_ID" --journal "$EVIDENCE/pedidos.jsonl" \
  --csv "$EVIDENCE/pedidos.csv" --summary "$EVIDENCE/k6-resumen.json" \
  --fault-utc "$FALLO_CONFIRMADO_UTC" > "$EVIDENCE/conciliacion-http.json"
```

Tomar `FALLO_CONFIRMADO_UTC` de la marca real con zona horaria. La herramienta compara cliente e ID de pedido, comprueba el conteo 201 contra el resumen y separa filas persistidas sin 201, posibles duplicados y efectos incompletos. El primer 201 posterior usa un POST **iniciado** después de la marca. Si la API sigue disponible, esa diferencia expresa el tiempo hasta la primera aceptación observada a la resolución del generador, sin establecer una interrupción. Registrar también la recuperación de negocio, la longitud de la cola y las desviaciones. La bitácora solo se activa para conciliación, con la carga de escritura local correspondiente.

## 2–6. Configuración y medición

- VM 214 utiliza `vmbr0` para acceso y gateway y `vmbr21` para datos. Completar ambos CIDR con el inventario autorizado. [Plantilla y reversión](README.md)
- Prometheus recolecta RabbitMQ en APP A, APP B y LB. Los tres requieren el plugin y reglas de red. Durante una caída comprobar los tres `up{job="pf-rabbitmq"}` y los gauges de colas por vhost. Grafana muestra pedidos HTTP 201/s y consolida las colas con máximo por vhost y cola. [Tablero](../observability/grafana/dashboard.json)
- En cada broker, comprobar `sudo docker exec logi-rabbitmq rabbitmq-plugins list -e -m`. Si falta `rabbitmq_prometheus`, en la ventana autorizada restringir primero 15692 al origen privado efectivo de Prometheus y luego habilitarlo con `sudo docker exec logi-rabbitmq rabbitmq-plugins enable rabbitmq_prometheus`. Repetir al recrear el contenedor y comprobar los tres objetivos antes del ensayo.
- Arrancar el agente en APP B con `LOGI_K3S_ROLES="rastreo facturacion notificaciones"` solo si los tres roles se han trasladado. Para una migración parcial indicar solo los roles efectivos. El agente también omite servicios Docker inactivos. [Configuración](../observability/README.md)
- Completar cantidades y precios atribuibles antes de calcular costos por capacidad y pedido. [FinOps](../docs/proyecto-final/finops.md)

## 7. Receptor SLO

El patch de Prometheus agrega Alertmanager del laboratorio. Su ruta entrega solo las alertas de presupuesto al webhook interno. El receptor registra `alert`, `status`, `starts_at`, `received_at` y el indicador de prueba. Verificar el flujo de una regla real cuando exista tráfico suficiente. Para una comprobación del cableado autorizada, usar port-forward local del Alertmanager, una notificación sintética identificada y el log del receptor:

```bash
kubectl -n logi-observabilidad port-forward svc/pf-alertmanager 9093:9093
```

En otra terminal:

```bash
curl -fsS -H 'Content-Type: application/json' --data \
  '[{"labels":{"alertname":"LogiAndesOrderBudgetFastBurn","test":"smoke"}}]' \
  http://127.0.0.1:9093/api/v2/alerts
kubectl -n logi-observabilidad logs deploy/pf-slo-receiver --since=5m
```

Buscar `"test": true` y `"status": "firing"`. Esta comprobación valida el transporte, sin demostrar que Prometheus activó la regla. Para comprobar la resolución se puede reenviar la misma combinación de labels con `endsAt` UTC actual tras haber recibido el firing. Conservar la evidencia e indicar que es sintética.

## 8. Presupuesto de latencia y tiempo de despliegue

**Objetivo inicial propuesto para el laboratorio:** p95 de `cursor.execute` ≤ **50 ms por familia de consulta** en carga habitual y pico 3×, con ≥ **100 spans de consulta por familia y ventana evaluada**. Separar las consultas de pedidos, SAGA y Outbox; informar por separado el perfil de carga, errores, cobertura de muestreo y series con muestra insuficiente. El indicador mide latencia visible por el cliente SQL, no duración exclusivamente del servidor ni latencia HTTP. El objetivo no es contractual y requiere caracterización bajo carga para ajustarse.

Usar ventanas separadas de carga estable y guardar el p95 y el conteo en un mismo instante. Para una ventana ilustrativa de cinco minutos:

```promql
histogram_quantile(0.95, sum by (le, logiandes_db_query) (increase(logiandes_sql_duration_seconds_bucket{job="pf-sql"}[5m])))
sum by (logiandes_db_query) (increase(logiandes_sql_duration_seconds_count{job="pf-sql"}[5m]))
```

**Tiempo de despliegue.** En una futura reconstrucción autorizada usar un solo equipo administrador y una bitácora fuera de Git. Iniciar antes del primer paso ejecutado, habiendo inventariado los insumos disponibles. Registrar si se reutilizan cachés, PVC, certificados, estado o imágenes para distinguir una reconstrucción completa de una reposición parcial. Incluir esperas y reintentos en el total. La marca final exige HTTP, negocio y traza del humo.

```bash
python3 deployment/record-rollout.py "$EVIDENCE/despliegue.jsonl" inicio
```

Ejecutar el mismo comando en cada hito, cambiando la fase por `infra_lista`, `datos_listos`, `imagenes_listas`, `servicios_listos`, `observabilidad_lista` y `humo_aprobado`. La herramienta registra UTC y tiempo monotónico por fase. Si hay un fallo, conservar el registro parcial, anotar diagnóstico y no marcar un hito sin su comprobación.
