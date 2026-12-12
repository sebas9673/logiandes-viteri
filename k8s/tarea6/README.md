# Tarea 6 — Interfaces HTTP en Kubernetes

Esta fase despliega las interfaces HTTP de saga, crédito, despacho, facturación, rastreo, notificaciones y relay. Cada rol ejecuta `python -m logiandes5 api` y se identifica mediante `SERVICE_ROLE`. `GET /healthz` indica que el servidor HTTP responde. `GET /api/<rol>/status` identifica el rol y devuelve `mode: http-only`.

Los pods sirven HTTP en el puerto 8080 sin conexiones a RabbitMQ ni PostgreSQL. Los workers existentes en APP A y APP B siguen a cargo del procesamiento. El WAF termina HTTPS y reenvía las solicitudes a Saga por Linkerd mTLS. Saga valida los JWT de Keycloak. La migración de los workers sigue pendiente.

## Preparar la imagen y el namespace

Desde la raíz del repositorio, construir la imagen con el Dockerfile existente:

```bash
docker build -t logiandes/t6:local services
```

Cargar esa imagen con el mismo nombre en el runtime de cada nodo que pueda alojar los pods. La política `Never` usa la imagen local y evita descargas desde un registry.

Para reconstruir el laboratorio, instalar primero Linkerd con sus CRD de políticas. El [manifiesto del namespace](namespace.yaml) habilita la inyección de Linkerd en `logiandes` y declara la denegación entrante por defecto documentada en el [ADR 0007](../../docs/adr/0007-malla-de-servicios.md). El [manifiesto de cuentas](serviceaccounts.yaml) crea las siete identidades de las APIs. La cuenta del WAF se crea con su propio overlay. Los pods de las APIs no montan tokens de ServiceAccount.

```bash
NS=logiandes
(
  set -e
  kubectl apply -f k8s/tarea6/namespace.yaml
  kubectl -n "$NS" apply -f k8s/tarea6/serviceaccounts.yaml
  kubectl -n "$NS" apply -f k8s/tarea6/politica-facturacion.yaml
  for rol in saga credito despacho facturacion rastreo notificaciones relay; do
    kubectl -n "$NS" apply --dry-run=server -f "k8s/tarea6/$rol.yaml"
    kubectl -n "$NS" apply -f "k8s/tarea6/$rol.yaml"
  done
  kubectl -n "$NS" rollout status deployment/saga
  kubectl -n "$NS" port-forward service/saga 8080:8080
)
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

[Instalación de Keycloak en `logi-auth`](keycloak/README.md) · [Entrada HTTPS y perfiles del WAF](waf/README.md)

## Validación JWT

`GET /api/<rol-del-servicio>/protected` requiere un access token Bearer con firma RS256, `iss=http://192.168.204.22:30880/realms/logiandes` y audiencia `logi-api`. Se comprueba `exp` y se valida `nbf` cuando está presente, porque Keycloak puede emitir access tokens sin esa restricción. Saga utiliza `OIDC_JWKS_URL` para descargar claves públicas del Service interno de Keycloak en `keycloak.logi-auth.svc.cluster.local:8080`. El valor de `iss` se valida por separado.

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

Para repetir la verificación de laboratorio, usar el `port-forward` a Saga descrito arriba y una terminal cliente aparte. Obtener los access tokens de `logi-m2m` con `grant_type=client_credentials` en el endpoint `/realms/logiandes/protocol/openid-connect/token` de Keycloak. En un realm de prueba reconstruido, solicitar un token válido con audiencia `logi-api` antes de añadir `despachador` al alcance del cliente y esperar `403`. Completar la [configuración de roles efectivos](keycloak/README.md#roles-efectivos-de-logi-m2m), emitir un token nuevo y esperar `200`. Sin Bearer el GET debe devolver `401`. Introducir los tokens en el aviso oculto y mantenerlos fuera de archivos y del historial.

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

Los códigos 401, 403 y 200 se observaron en Saga el 12 de diciembre de 2026. [Resultados y límites de las pruebas](../../docs/tarea6/resultados-pruebas.md#autorización-jwt-en-saga-12-12-2026)
