# Tarea 7 — Despliegue y pruebas de escalado

El 16/12/2026 Saga respondió HTTP 200 en `/metrics` y creó el pedido 15333 con JWT de Keycloak, HTTP 201. El nodo K3s tiene 4 GiB y usaba aproximadamente 1,95 GiB antes de añadir la observabilidad. APP B es primario por HAProxy. APP A tiene recuperación WAL pendiente y aloja RabbitMQ AMQPS. [Registro de KVM](registro-kvm.md)

Las corridas de rampa y pico y el escalado previo de Facturación y Notificaciones tienen resultados registrados. La primera sostenida se interrumpió y la corrida final completó 20 minutos con 4.801 pedidos HTTP 201 y 75 solicitudes de autenticación, para un total de 4.876 solicitudes HTTP. Siguen pendientes la comparación antes/después y la validación operativa de Rastreo y de la sonda AMQP. Las reglas UFW manuales, la persistencia de `pg_hba.conf` y los Secrets dependen de la instalación. [Resultados y evidencias](resultados.md)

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
- Capacidad. Saga 2–3 réplicas, Facturación y Notificaciones 0–2 y Rastreo 1–2. Con el pool actual pueden abrirse hasta nueve conexiones de API al primario con tres pods. Revisar también el consumo del proxy, Keycloak, los workers existentes y PostgreSQL. Prometheus retiene dos días o 1 GB y pide un PVC de 2 GiB. Grafana pide 1 GiB y replica los límites operativos conocidos de 500m CPU y 384Mi de memoria, con liveness tras 300 s. `local-path` depende del disco de la VM y los PVC se conservan durante la reversión.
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

Confirmar que existen `saga-postgres` con `PGUSER` y `PGPASSWORD`, Service `saga`, ServiceAccounts y Linkerd de Tarea 6. Conservar la revisión anterior de Saga para rollback. Durante esta fase Saga puede seguir con una réplica. Usar el manifiesto de Saga de Tarea 7 como definición del Deployment durante la prueba, ya que la Tarea 6 carece del puerto dedicado para métricas.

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
kubectl apply --dry-run=server -f scaling/hpa.yaml
kubectl apply -f scaling/hpa.yaml
kubectl -n logiandes describe hpa saga
```

Si discovery anuncia otra versión, usar esa versión en la consulta al recurso. Verificar que responde un valor por pod Saga, incluso con cero tráfico. El contador exporta una serie inicial para cada pod. El objetivo inicial es 3 POST/s por pod y CPU del contenedor `api` al 60 % de su request. El HPA usa la mayor recomendación y deja 180 s de estabilización para la bajada.

Grafana es opcional durante la puesta en marcha con 4 GiB. Si hay margen, instalar con `helm upgrade --install grafana-t7 grafana-community/grafana -n logi-observabilidad --version 15.2.0 -f k8s/tarea7/observabilidad/grafana.values.yaml --wait`. Acceder por `kubectl -n logi-observabilidad port-forward svc/grafana-t7 3000:80` con la cuenta del Secret de Helm, sin registrar su contraseña. Para los paneles, usar las consultas del [capturador](../../tests/tarea7/capturar.sh). Usar también k6 para latencia del cliente y respuestas WAF, que pueden no llegar a Saga.

## 3. KEDA y traslado temporal de consumidores

En el equipo administrador, usar la CA pública de la Tarea 5 obtenida del directorio privado de certificados. Si no hay release previo de KEDA, instalarla en `keda`. Los manifests del alias DNS asumen que el operador reside allí. Adaptar la ubicación si se reutiliza un operador en otro namespace.

Antes de desplegar los workers, construir e importar su imagen con una etiqueta distinta de la imagen anterior. Con `imagePullPolicy: Never`, esto evita que el pod ejecute una copia local que carezca del módulo de readiness. Mantener la etiqueta anterior disponible para rollback.

```bash
docker build --platform "linux/$K8S_ARCH" -t logiandes/t7-worker-readiness:local services
docker save logiandes/t7-worker-readiness:local | ssh "$K8S_SSH" 'sudo -n k3s ctr -n k8s.io images import -'
```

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
kubectl apply --dry-run=server -f k8s/tarea7/workers.yaml -f scaling/scaledobjects.yaml
```

En APP B, pausar solo los tres consumidores equivalentes. Relay, SAGA, crédito y despacho continúan en APP A y conservan el flujo Outbox.

```bash
cd ~/services
sudo docker compose -f compose.app-b.yml stop facturacion rastreo notificaciones
```

En el equipo administrador:

```bash
kubectl apply -f k8s/tarea7/workers.yaml -f scaling/scaledobjects.yaml
kubectl -n logiandes get scaledobject,hpa,deploy
kubectl -n logiandes describe scaledobject worker-facturacion
kubectl -n logiandes describe scaledobject worker-notificaciones
kubectl -n logiandes describe scaledobject worker-rastreo
```

Facturación y Notificaciones activan de cero con mensajes listos y buscan 20 mensajes por réplica. Rastreo usa el mismo objetivo y conserva una réplica para reducir la espera del primer evento de seguimiento. La sonda `exec` comprueba el registro del consumidor y el progreso reciente del bucle AMQP. El procesamiento de extremo a extremo requiere evidencia de ACK, drenaje de colas y efectos persistidos. Kubernetes reinicia el contenedor si Python termina. Si KEDA no queda Ready o los workers no consumen, revertir el traslado antes de generar carga.

## 4. Ejecución y captura

Confirmar el perfil WAF base de 40 solicitudes/s y retirar el perfil temporal de 3 solicitudes/s mediante el procedimiento documentado si se encuentra activo. Mantener CRS, Linkerd, HTTPS y validación del certificado WAF. Si el certificado usa un nombre en vez de la IP, configurar `WAF_URL` y DNS. `SSL_CERT_FILE` apunta a la CA o certificado confiable del laboratorio.

k6 usa `LOGI_CLIENT_SECRET` para solicitar un JWT de `logi-m2m` con `client_credentials`. Confirmar que el token efectivo contiene `cliente-corporativo` y la audiencia `logi-api`. La vigencia observada es 299 s. Cada VU usa `expires_in` y renueva su propia caché al quedar menos de 60 s. La autenticación registra HTTP 200 y métricas separadas del POST de pedidos, que espera HTTP 201. Ejecutar la obtención del token desde la red privada porque el endpoint de Keycloak usa HTTP. Mantener deshabilitado el debug HTTP de k6 durante las corridas con credenciales. [ADR 0008](../adr/0008-validacion-jwt.md)

En una terminal, con port-forward de Prometheus activo y un alias SSH a APP A con acceso de lectura a RabbitMQ:

```bash
export RUN_ID=$(date -u +%Y%m%dT%H%M%SZ)
EVIDENCE_DIR="$HOME/t7-evidencias/$RUN_ID"
BROKER_SSH=logi-app-a bash tests/tarea7/capturar.sh "$EVIDENCE_DIR/muestras"
```

En otra terminal, copiar el mismo `RUN_ID` y usar uno nuevo para cada corrida. Ejecutar los perfiles por separado tras revisar que la corrida anterior drenó la cola.

```bash
export PERFIL=rampa
: "${RUN_ID:?Exporta el mismo RUN_ID del capturador}"
EVIDENCE_DIR="$HOME/t7-evidencias/$RUN_ID"
mkdir -p -- "$EVIDENCE_DIR"
export SSL_CERT_FILE=/ruta/privada/waf-ca.crt
(
  read -rs -p 'Secreto de logi-m2m: ' LOGI_CLIENT_SECRET; printf '\n'
  export LOGI_CLIENT_SECRET
  k6 run --summary-export "$EVIDENCE_DIR/k6-$PERFIL-resumen.json" \
    --out "json=$EVIDENCE_DIR/k6-$PERFIL-datos.json" tests/tarea7/pedidos.js
)
```

Las tasas objetivo son 1→3→8→1 en rampa, 2→10→2 en pico y 4 solicitudes/s durante 20 minutos en sostenida. Identificar cada lote con `RUN_ID` para conciliar pedidos, SAGA, Outbox y colas. La captura busca una muestra cada 15 s y hace una sola consulta de colas por muestra. Reportar tasas efectivas, p95 de cliente y de Saga por separado, estados HTTP, CPU, RAM, réplicas, mensajes listos y no confirmados e iteraciones descartadas. Los umbrales nuevos son prospectivos y permiten configurar una meta de p95 aprobada. [Umbrales de carga](../../load/README.md) · [Estructura de evidencias](evidencias/README.md)

## Reversión

Detener k6, quitar los tres ScaledObjects y bajar los tres Deployments de workers a cero. Esperar la terminación de los pods y verificar que los mensajes no confirmados se reprocesan mediante la semántica de RabbitMQ y la idempotencia existente. En APP B, reanudar `sudo docker compose -f compose.app-b.yml start facturacion rastreo notificaciones`. Conservar Relay, colas y volúmenes.

```bash
kubectl -n logiandes delete scaledobject worker-facturacion worker-notificaciones worker-rastreo
kubectl -n logiandes scale deploy/worker-facturacion deploy/worker-notificaciones deploy/worker-rastreo --replicas=0
kubectl -n logiandes get pods -l 'app in (worker-facturacion,worker-notificaciones,worker-rastreo)'
kubectl -n logiandes delete hpa saga
kubectl -n logiandes rollout undo deploy/saga
kubectl -n logiandes scale deploy/saga --replicas=1
kubectl -n logiandes rollout status deploy/saga
```

Si la observabilidad T7 es nueva y sobra al concluir, desinstalar solo los releases propios previa revisión. Conservar PVC y evidencias. [ADR 0010](../adr/0010-estrategia-escalado.md)

Referencias de configuración [Prometheus Adapter](https://github.com/kubernetes-sigs/prometheus-adapter/blob/master/docs/config.md), [scaler RabbitMQ de KEDA](https://keda.sh/docs/2.19/scalers/rabbitmq-queue/) y [Grafana con Helm](https://grafana.com/docs/grafana/latest/setup-grafana/installation/helm/).
