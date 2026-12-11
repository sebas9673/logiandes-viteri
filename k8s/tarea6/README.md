# Tarea 6 — Interfaces HTTP en Kubernetes

Esta fase despliega las interfaces HTTP de saga, crédito, despacho, facturación, rastreo, notificaciones y relay. Cada rol ejecuta `python -m logiandes5 api` y se identifica mediante `SERVICE_ROLE`. `GET /healthz` indica que el servidor HTTP responde. `GET /api/<rol>/status` identifica el rol y devuelve `mode: http-only`.

Los pods sirven HTTP en el puerto 8080 sin conexiones a RabbitMQ ni PostgreSQL. Los workers existentes en APP A y APP B siguen a cargo del procesamiento. Quedan pendientes la migración de los workers y la integración JWT/WAF.

## Preparar la imagen y el namespace

Desde la raíz del repositorio, construir la imagen con el Dockerfile existente:

```bash
docker build -t logiandes/t6:local services
```

Cargar esa imagen con el mismo nombre en el runtime de cada nodo que pueda alojar los pods. La política `Never` usa la imagen local y evita descargas desde un registry.

El repositorio no contiene los ServiceAccount del clúster. Los manifiestos referencian un ServiceAccount homónimo por rol y usan el namespace elegido al aplicar. Verificar los nombres y el namespace antes del despliegue. Los pods no montan tokens de ServiceAccount.

```bash
NS=logiandes  # Sustituir por el namespace existente del laboratorio.
kubectl -n "$NS" get serviceaccounts saga credito despacho facturacion rastreo notificaciones relay
kubectl -n "$NS" apply --dry-run=server -f k8s/tarea6/
kubectl -n "$NS" apply -f k8s/tarea6/
kubectl -n "$NS" rollout status deployment/saga
kubectl -n "$NS" port-forward service/saga 8080:8080
```

Desde otra terminal:

```bash
curl --fail http://localhost:8080/healthz
curl --fail http://localhost:8080/api/saga/status
```

Para comprobar los demás roles, repetir el `rollout status` y el `port-forward` con el nombre de su servicio, y usar ese mismo nombre en la ruta de estado.
