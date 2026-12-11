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
NS=logiandes  # La política de Facturación está definida en este namespace.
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

## Política Zero Trust de Facturación

El puerto HTTP 8080 de Facturación deniega el acceso por defecto. La única identidad autorizada por esta política es el ServiceAccount `saga` de `logiandes`, autenticado por mTLS. Para comprobarlo, Facturación, Saga y Notificaciones deben tener proxy Linkerd. Elegir además un pod existente sin proxy, con Python y alcance al Service de Facturación. Revisar que no haya otras autorizaciones aplicables al mismo destino.

```bash
kubectl -n logiandes get pods -l 'app.kubernetes.io/name in (facturacion,saga,notificaciones)' \
  -o 'custom-columns=POD:.metadata.name,SA:.spec.serviceAccountName,CONTAINERS:.spec.containers[*].name,INIT:.spec.initContainers[*].name'
kubectl -n logiandes apply --dry-run=server -f k8s/tarea6/politica-facturacion.yaml
kubectl -n logiandes apply -f k8s/tarea6/politica-facturacion.yaml
```

Usar el Service dentro del clúster para las tres solicitudes. La prueba exige un código exacto y falla si hay un error de DNS, conexión o tiempo de espera.

```bash
probar_facturacion() {
  kubectl -n "$1" exec -i "$2" -c "$3" -- python - "$4" <<'PY'
import sys
from urllib.error import HTTPError
from urllib.request import ProxyHandler, build_opener

url = "http://facturacion.logiandes.svc:8080/api/facturacion/status"
try:
    with build_opener(ProxyHandler({})).open(url, timeout=5) as response:
        status = response.status
except HTTPError as error:
    status = error.code

expected = int(sys.argv[1])
print(f"HTTP {status} (esperado: {expected})")
sys.exit(status != expected)
PY
}

probar_facturacion logiandes deployment/saga api 200
probar_facturacion logiandes deployment/notificaciones api 403

# Sustituir los valores por un pod y un contenedor con Python que ya existan.
NS_SIN_MALLA=logiandes
POD_SIN_MALLA=nombre-del-pod
CONTENEDOR_SIN_MALLA=api
kubectl -n "$NS_SIN_MALLA" get pod "$POD_SIN_MALLA" \
  -o 'custom-columns=POD:.metadata.name,CONTAINERS:.spec.containers[*].name,INIT:.spec.initContainers[*].name'
# Confirmar que no figura linkerd-proxy antes de ejecutar la sonda.
probar_facturacion "$NS_SIN_MALLA" "pod/$POD_SIN_MALLA" "$CONTENEDOR_SIN_MALLA" 403
```

## Emisor OIDC del laboratorio

[Instalación de Keycloak en `logi-auth`](keycloak/README.md). La integración con WAF sigue pendiente.

## Validación JWT

`GET /api/<rol-del-servicio>/protected` requiere un access token Bearer con firma RS256, `iss=http://192.168.204.22:30880/realms/logiandes` y audiencia `logi-api`. Se comprueba `exp` y se valida `nbf` cuando está presente, porque Keycloak puede emitir access tokens sin esa restricción. Las claves públicas se leen del JWKS de ese emisor.

La ruta de demostración permite cualquiera de estos roles de realm: `cliente-corporativo`, `despachador` o `auditor`. Responde `401` ante credenciales ausentes o inválidas y `403` si la firma y los claims son válidos pero falta un rol autorizado. `/healthz` y la ruta informativa `/status` conservan su acceso anterior. Linkerd sigue aplicando sus propias políticas de red.

Desde la raíz del repositorio, con un entorno Python de desarrollo activo:

```bash
python -m pip install -r services/requirements.txt
cd services
python -m unittest discover -s tests -v
SERVICE_ROLE=saga python -m logiandes5 api
```

Desde otra terminal, comprobar salud y rechazo sin token:

```bash
curl -i http://127.0.0.1:8080/healthz
curl -i http://127.0.0.1:8080/api/saga/protected
```

Para verificar con Keycloak en el laboratorio, usar un access token de un usuario al que se haya asignado uno de los roles del realm. Introducirlo en el aviso oculto. Repetir con un token válido de un usuario sin esos roles para observar `403`.

```bash
python - <<'PY'
from getpass import getpass
from urllib.error import HTTPError
from urllib.request import Request, urlopen

request = Request(
    "http://127.0.0.1:8080/api/saga/protected",
    headers={"Authorization": "Bearer " + getpass("Access token: ")},
)
try:
    with urlopen(request, timeout=10) as response:
        print(f"HTTP {response.status}")
except HTTPError as response:
    print(f"HTTP {response.status}")
PY
```

El Dockerfile existente instala `services/requirements.txt`; reconstruir la imagen incorpora PyJWT con soporte criptográfico. El JWKS usa HTTP en la red privada del laboratorio, por lo que la confianza en las claves depende de esa red. Para producción, el emisor y el JWKS requieren HTTPS de confianza.
