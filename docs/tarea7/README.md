# Tarea 7 — Despliegue y pruebas de escalado

El 16/12/2026 Saga respondió HTTP 200 en `/metrics` y creó el pedido 15333 con JWT de Keycloak, HTTP 201. El nodo K3s tiene 4 GiB y usaba aproximadamente 1,95 GiB antes de añadir la observabilidad. APP B es primario por HAProxy. APP A tiene recuperación WAL pendiente y aloja RabbitMQ AMQPS. [Registro de KVM](registro-kvm.md)

## Antes de desplegar

Desde un equipo Linux con Bash, Helm, k6 y acceso autorizado al clúster, ejecutar:

```bash
helm list -A
kubectl get deploy,sts,svc -A | grep -Ei 'prometheus|grafana|adapter|keda|metrics-server'
kubectl get apiservice | grep -E 'metrics.k8s.io'
kubectl get storageclass
kubectl top node
kubectl describe node
```

El repositorio carecía de configuración T7 para estos componentes. El inventario del clúster sigue pendiente. Si existe Prometheus, reutilizarlo incorporando el scrape `saga-t7` y autorizando su identidad exacta para el puerto 9090. Si existe Adapter, añadir la regla a su instalación y conservar las demás reglas. Verificar los dueños de `custom.metrics.k8s.io` y `external.metrics.k8s.io` antes de instalar. Reutilizar Grafana y KEDA si están operativos.

- Red. Confirmar rutas y autorizar en UFW solo el origen efectivo de los pods de la VM 214 (comprobar SNAT) hacia LB TCP 5432 y RabbitMQ TCP 5671. Confirmar que el backend activo de HAProxy es APP B. Antes de carga, persistir mediante la configuración administrada de Patroni del primario la regla `hostssl` SCRAM de menor alcance correspondiente a la base `postgres`, usuario `logi_t5` y origen que ve PostgreSQL. Comparar con `pg_hba_file_rules` y confirmar recarga y acceso. Evitar editar a ciegas archivos generados o intervenir APP A.
- TLS. Conservar `PGSSLMODE=require` y TLS con verificación de CA y hostname para RabbitMQ. La excepción Linkerd en 5432 reconcilia la observada en Saga. El bypass de salida en los workers se limita a 5432 y 5671 para conservar los clientes TLS nativos. El bypass no proporciona mTLS de Linkerd en esos puertos. Las políticas entrantes existentes y la validación JWT siguen vigentes. El TLS de PostgreSQL con `require` cifra la sesión. La validación de identidad con `verify-full` requiere antes un nombre y CA de PostgreSQL adecuados.
- Capacidad. Saga 2–3 réplicas, workers KEDA 0–2 por cola y Rastreo 0–1 manual. Con el pool actual pueden abrirse hasta nueve conexiones de API al primario con tres pods. Revisar también el consumo del proxy, Keycloak, los workers existentes y PostgreSQL. Prometheus retiene dos días o 1 GB y pide un PVC de 2 GiB. Grafana pide 1 GiB y se habilita después de comprobar margen. `local-path` depende del disco de la VM y los PVC se conservan durante la reversión. Si aparece presión de memoria, OOM o latencia sostenida, detener k6 y posponer Grafana o los workers. Los valores son iniciales y dependen de la memoria asignable del nodo.
- RabbitMQ. Comprobar que las colas quorum tienen mayoría, leader y permisos de lectura del usuario de cada rol, además de los permisos de publicación de Tarea 5 que se usan en reintentos. Un `ping` por sí solo no comprueba entrega. El scaler usa AMQPS con la CA existente, vhost `/` y el nombre SAN `rmq-a`. El Service headless en `keda` resuelve ese nombre al APP A. Verificar el SAN de la instalación antes de aplicar y el estado Ready de cada ScaledObject antes de cargar. La longitud AMQP se interpreta como mensajes listos; capturar aparte los no confirmados.

## 1. Imagen local y Saga

En el equipo Linux que tenga Docker y una copia de trabajo con estos archivos, construir para la arquitectura del nodo y transferir por SSH. Sustituir el destino SSH por el alias autorizado de VM 214. El repositorio puede permanecer en el equipo administrador.

```bash
K8S_SSH=logi-k8s
K8S_ARCH=$(kubectl get node logi-k8s -o jsonpath='{.status.nodeInfo.architecture}')
test -n "$K8S_ARCH" && docker build --platform "linux/$K8S_ARCH" -t logiandes/t7-scale:local services
docker save logiandes/t7-scale:local | ssh "$K8S_SSH" 'sudo -n k3s ctr -n k8s.io images import -'
ssh "$K8S_SSH" 'sudo -n k3s ctr -n k8s.io images ls | grep logiandes/t7-scale'
```

Confirmar que existen `saga-postgres` con `PGUSER` y `PGPASSWORD`, Service `saga`, ServiceAccounts y Linkerd de Tarea 6. Conservar la revisión anterior de Saga para rollback. Aplicar únicamente estos archivos de Tarea 7; durante esta fase Saga puede seguir con una réplica.

```bash
kubectl -n logiandes get secret saga-postgres
kubectl -n logiandes rollout history deploy/saga
kubectl apply --dry-run=server -f k8s/tarea7/saga.yaml
kubectl apply -f k8s/tarea7/saga.yaml
kubectl -n logiandes rollout status deploy/saga
kubectl -n logiandes exec deploy/saga -c api -- python -c 'from logiandes5.core import transaction
with transaction() as cur:
    cur.execute("SELECT pg_is_in_recovery()")
    assert cur.fetchone() == (False,)
print("Conexión al primario verificada")'
```

## 2. Observabilidad y HPA

En una instalación sin herramientas equivalentes, preparar los repositorios. Las versiones iniciales de los charts renderizadas localmente son Adapter 5.4.4, Grafana 15.2.0 y KEDA 2.19.0. Confirmar compatibilidad y registrar las versiones efectivas antes de instalar. Para Prometheus se incluye una instalación autónoma. El Adapter y Grafana consultan su Service privado. El scrape usa la identidad mTLS de Prometheus y el puerto 9090 de cada pod Saga, sin tocar la política del puerto 8080.

```bash
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo add grafana-community https://grafana-community.github.io/helm-charts
helm repo add kedacore https://kedacore.github.io/charts
helm repo update
helm search repo prometheus-community/prometheus-adapter --versions | head
helm search repo grafana-community/grafana --versions | head
helm search repo kedacore/keda --versions | head
```

```bash
ADAPTER_CHART=${ADAPTER_CHART:-5.4.4}
kubectl apply -f k8s/tarea7/observabilidad/prometheus.yaml
kubectl apply -f k8s/tarea7/observabilidad/politica-metricas.yaml
kubectl -n logi-observabilidad rollout status deploy/prometheus-t7
helm upgrade --install adapter-t7 prometheus-community/prometheus-adapter \
  -n logi-observabilidad --version "$ADAPTER_CHART" \
  -f k8s/tarea7/observabilidad/adapter.values.yaml --wait
```

En una terminal aparte ejecutar `kubectl -n logi-observabilidad port-forward svc/prometheus-t7 9090:9090`. Confirmar `up=1`, etiquetas y al menos dos scrapes antes de habilitar HPA:

```bash
curl -fsSG http://127.0.0.1:9090/api/v1/query --data-urlencode 'query=up{job="saga-t7"}'
kubectl get --raw /apis/custom.metrics.k8s.io
kubectl get --raw '/apis/custom.metrics.k8s.io/v1beta1/namespaces/logiandes/pods/*/logiandes_orders_rps?labelSelector=app.kubernetes.io%2Fname%3Dsaga'
kubectl top pod -n logiandes --containers
kubectl apply --dry-run=server -f k8s/tarea7/hpa.yaml
kubectl apply -f k8s/tarea7/hpa.yaml
kubectl -n logiandes describe hpa saga
```

Si discovery anuncia otra versión, usar esa versión en la consulta al recurso. Verificar que responde un valor por pod Saga, incluso con cero tráfico. El contador exporta una serie inicial para cada pod. El objetivo inicial es 3 POST/s por pod y CPU del contenedor `api` al 60 % de su request. El HPA usa la mayor recomendación y deja 180 s de estabilización para la bajada.

Grafana es opcional durante la puesta en marcha con 4 GiB. Si hay margen, instalar con `helm upgrade --install grafana-t7 grafana-community/grafana -n logi-observabilidad --version 15.2.0 -f k8s/tarea7/observabilidad/grafana.values.yaml --wait`. Acceder por `kubectl -n logi-observabilidad port-forward svc/grafana-t7 3000:80` con la cuenta del Secret de Helm, sin registrar su contraseña. Para los paneles, usar las consultas del [capturador](../../tests/tarea7/capturar.sh). Usar también k6 para latencia del cliente y respuestas WAF, que pueden no llegar a Saga.

## 3. KEDA y traslado temporal de consumidores

En el equipo administrador, usar la CA pública de la Tarea 5 obtenida del directorio privado de certificados. Si no hay release previo de KEDA, instalarla en `keda`. Los manifests del alias DNS asumen que el operador reside allí. Adaptar la ubicación si se reutiliza un operador en otro namespace.

```bash
KEDA_CHART=${KEDA_CHART:-2.19.0}
: "${RABBIT_CA:?Define la ruta local de la CA pública de RabbitMQ}"
helm upgrade --install keda kedacore/keda -n keda --create-namespace \
  --version "$KEDA_CHART" -f k8s/tarea7/keda/values.yaml --wait
kubectl apply -f k8s/tarea7/keda/dns-rabbitmq.yaml
kubectl -n logiandes create secret generic rabbitmq-t7-ca \
  --from-file=ca.crt="$RABBIT_CA" --from-literal=tls=enable \
  --from-literal=host='amqps://rmq-a:5671/%2F'
for rol in facturacion rastreo notificaciones; do
  (
    read -rs -p "Contraseña RabbitMQ de logi-$rol: " pass; printf '\n'
    test -n "$pass" || exit 1
    kubectl -n logiandes create secret generic "worker-$rol-amqp" \
      --from-literal="username=logi-$rol" --from-file=password=<(printf '%s' "$pass")
  ) || break
done
kubectl -n logiandes get secret rabbitmq-t7-ca worker-facturacion-amqp worker-rastreo-amqp worker-notificaciones-amqp
kubectl apply --dry-run=server -f k8s/tarea7/workers.yaml -f k8s/tarea7/keda/scaledobjects.yaml
```

En APP B, pausar solo los tres consumidores equivalentes. Relay, SAGA, crédito y despacho continúan en APP A y conservan el flujo Outbox.

```bash
cd ~/services
sudo docker compose -f compose.app-b.yml stop facturacion rastreo notificaciones
```

En el equipo administrador:

```bash
kubectl apply -f k8s/tarea7/workers.yaml -f k8s/tarea7/keda/scaledobjects.yaml
kubectl -n logiandes scale deploy/worker-rastreo --replicas=1
kubectl -n logiandes get scaledobject,hpa,deploy
kubectl -n logiandes describe scaledobject worker-facturacion
kubectl -n logiandes describe scaledobject worker-notificaciones
```

Facturación y Notificaciones activan de cero con mensajes listos y buscan 20 mensajes por réplica. Rastreo es manual. El primer apply de los Deployments KEDA puede iniciar una réplica hasta que el controlador ajuste la escala. Si KEDA no queda Ready o los workers no consumen, revertir el traslado antes de generar carga.

## 4. Ejecución y captura

Confirmar el perfil WAF base de 40 solicitudes/s y retirar únicamente cualquier perfil temporal de 3 solicitudes/s mediante el procedimiento ya documentado, si corresponde. Mantener CRS, Linkerd, HTTPS y validación del certificado. Si el certificado WAF no incluye la IP como SAN, usar su nombre certificado mediante `WAF_URL` y DNS. `SSL_CERT_FILE` debe apuntar a la CA o certificado autofirmado confiable del laboratorio. Usar un JWT de prueba con `cliente-corporativo`, audiencia `logi-api` y vigencia suficiente para toda la corrida más margen. Solicitarlo por un flujo autorizado de Keycloak e introducirlo sin imprimirlo. Si la vigencia no alcanza, resolver la emisión de prueba antes de iniciar la sostenida.

En una terminal, con port-forward de Prometheus activo y un alias SSH a APP A con acceso de lectura a RabbitMQ:

```bash
EVIDENCE_DIR="$HOME/t7-evidencias/$(date -u +%Y%m%dT%H%M%SZ)"
BROKER_SSH=logi-app-a bash tests/tarea7/capturar.sh "$EVIDENCE_DIR"
```

En otra terminal, usar el mismo directorio y reemplazar `PERFIL` por `rampa`, `pico` y `sostenida` en corridas separadas, tras revisar que la corrida anterior drenó la cola.

```bash
export PERFIL=rampa
export RUN_ID=$(date -u +%Y%m%dT%H%M%SZ)
export SSL_CERT_FILE=/ruta/privada/waf-ca.crt
read -rs -p 'JWT de cliente de prueba: ' LOGI_JWT; printf '\n'
export LOGI_JWT
k6 run --out "json=$EVIDENCE_DIR/k6-$RUN_ID.json" tests/tarea7/pedidos.js
unset LOGI_JWT
```

Las tasas objetivo son 1→3→8 en rampa, pico de 10 y sostenida de 4 solicitudes/s durante 20 min. Todas son solicitudes reales que crean pedidos si se aceptan. Identificar cada lote con `RUN_ID` para conciliar pedidos, SAGA, Outbox y colas sin borrarlos. La captura intenta espaciar muestras cada 15 s y registra diagnósticos cuando falla una consulta. Reportar tasas efectivas, p95 de cliente y de Saga por separado, estados HTTP, CPU, RAM, réplicas, mensajes listos y no confirmados y `dropped_iterations`. Un resultado ausente se registra como ausencia de evidencia. Los objetivos de la configuración no son mediciones ni certifican SLO. Si el pico no cruza un umbral, ajustar de forma gradual con base en la capacidad observada.

## Reversión

Detener k6, quitar los dos ScaledObjects y bajar los tres Deployments de workers a cero. Esperar la terminación de los pods y verificar que los mensajes no confirmados se reprocesan mediante la semántica de RabbitMQ y la idempotencia existente. En APP B, reanudar `sudo docker compose -f compose.app-b.yml start facturacion rastreo notificaciones`. Conservar Relay, colas y volúmenes.

```bash
kubectl -n logiandes delete scaledobject worker-facturacion worker-notificaciones
kubectl -n logiandes scale deploy/worker-facturacion deploy/worker-notificaciones deploy/worker-rastreo --replicas=0
kubectl -n logiandes get pods -l 'app in (worker-facturacion,worker-notificaciones,worker-rastreo)'
kubectl -n logiandes delete hpa saga
kubectl -n logiandes rollout undo deploy/saga
kubectl -n logiandes scale deploy/saga --replicas=1
kubectl -n logiandes rollout status deploy/saga
```

Si la observabilidad T7 es nueva y sobra al concluir, desinstalar solo los releases propios previa revisión. Conservar PVC y evidencias. [ADR 0010](../adr/0010-estrategia-escalado.md)

Referencias de configuración [Prometheus Adapter](https://github.com/kubernetes-sigs/prometheus-adapter/blob/master/docs/config.md), [scaler RabbitMQ de KEDA](https://keda.sh/docs/2.19/scalers/rabbitmq-queue/) y [Grafana con Helm](https://grafana.com/docs/grafana/latest/setup-grafana/installation/helm/).
