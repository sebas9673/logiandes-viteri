# Keycloak para LogiAndes

Keycloak 26.8.2 se ejecuta en `logi-auth` con una réplica y almacenamiento local persistente de 1 GiB. Usa `start-dev`, base local `dev-file` y HTTP. **Configuración exclusiva de laboratorio, inadecuada para producción.** El NodePort `30880` debe permanecer accesible únicamente desde la red privada autorizada. Verificar ese alcance en la red o firewall del laboratorio, ya que NodePort puede escuchar en varias interfaces. La interfaz de gestión del contenedor en `9000` queda fuera del Service. No reutilizar credenciales de producción en este entorno HTTP.

## Instalar desde la consola de logi-k8s

Ejecutar con Bash desde la raíz del repositorio. Comprobar que la clase `local-path` corresponde al aprovisionador local del laboratorio y que el puerto `30880` está libre. Elegir una IP **privada fija** o un nombre DNS estable resoluble tanto desde las VM como desde el navegador. El emisor usa esa dirección para emitir los tokens y publicar los endpoints OIDC. [Configuración de hostname de Keycloak](https://www.keycloak.org/server/hostname)

```bash
kubectl get nodes -o wide
kubectl get storageclass local-path
kubectl get services -A
kubectl apply -f k8s/tarea6/keycloak/namespace.yaml

read -r -p 'IP privada fija o DNS de logi-k8s (sin esquema ni puerto): ' KC_HOST
test -n "$KC_HOST" && BASE_URL="http://${KC_HOST}:30880" &&
  kubectl -n logi-auth create configmap keycloak-endpoint --from-literal="base-url=$BASE_URL"
```

Crear una vez el Secret fuera de Git. Guardar las contraseñas en el gestor de secretos del laboratorio. Los archivos temporales tienen acceso restringido y se eliminan al terminar el bloque.

```bash
(
  set -eu
  umask 077
  tmp=$(mktemp -d)
  trap 'rm -f -- "$tmp/admin-username" "$tmp/admin-password" "$tmp/m2m-client-secret"; rmdir -- "$tmp"' EXIT
  read -r -p 'Usuario administrador inicial: ' admin_user
  read -rs -p 'Contraseña del administrador inicial: ' admin_pass; printf '\n'
  read -rs -p 'Secreto fuerte para logi-m2m: ' m2m_secret; printf '\n'
  test -n "$admin_user" && test -n "$admin_pass" && test -n "$m2m_secret" || exit 1
  printf '%s' "$admin_user" > "$tmp/admin-username"
  printf '%s' "$admin_pass" > "$tmp/admin-password"
  printf '%s' "$m2m_secret" > "$tmp/m2m-client-secret"
  kubectl -n logi-auth create secret generic keycloak-credentials \
    --from-file="admin-username=$tmp/admin-username" \
    --from-file="admin-password=$tmp/admin-password" \
    --from-file="m2m-client-secret=$tmp/m2m-client-secret"
)
```

```bash
kubectl apply --dry-run=server -k k8s/tarea6/keycloak/
kubectl apply -k k8s/tarea6/keycloak/
kubectl -n logi-auth rollout status deployment/keycloak --timeout=10m
kubectl -n logi-auth get deployment,service,pvc
```

Kustomize monta el realm JSON como ConfigMap. Keycloak sustituye el marcador del secreto de `logi-m2m` al importar. Si el realm ya existe en el PVC, el arranque conserva su configuración. Los cambios posteriores se administran en Keycloak. Cambiar el JSON o el Secret por sí solo no rota un secreto de cliente ya importado. [Importación de realms](https://www.keycloak.org/server/importExport)

## Realm y clientes

El realm `logiandes` define `cliente-corporativo`, `despachador` y `auditor`. Para el flujo interactivo, crear un usuario de prueba y asignarle el rol correspondiente desde la consola de administración.

| Cliente | Flujo | Configuración |
|---|---|---|
| `logi-web` | Authorization Code + PKCE S256 | Cliente público. Redirección de prueba exacta: `http://127.0.0.1:8080/callback`. Ajustar esa URI en Keycloak si el cliente de prueba usa otra. |
| `logi-m2m` | Client Credentials | Cliente confidencial con cuenta de servicio. |

Ambos clientes incluyen `logi-api` en `aud` del access token. La audiencia identifica el destino del token. Las API aún deben validar emisor, firma, audiencia y permisos.

## Comprobar Discovery y JWKS

Ejecutar el bloque desde una VM cliente con Python 3 y la misma URL privada que usa el navegador. Desde el navegador, abrir también la URL de Discovery que imprime el bloque para comprobar el acceso por esa ruta.

```bash
read -r -p 'URL base configurada, incluida http:// y :30880: ' BASE_URL
python3 - "${BASE_URL%/}" <<'PY'
import json
import sys
from urllib.request import urlopen

issuer = sys.argv[1] + "/realms/logiandes"
discovery = issuer + "/.well-known/openid-configuration"
with urlopen(discovery, timeout=10) as response:
    metadata = json.load(response)

if metadata["issuer"] != issuer:
    raise SystemExit(f"Emisor inesperado: {metadata['issuer']}")
jwks_uri = metadata["jwks_uri"]
if jwks_uri != issuer + "/protocol/openid-connect/certs":
    raise SystemExit(f"URL JWKS inesperada: {jwks_uri}")
with urlopen(jwks_uri, timeout=10) as response:
    jwks = json.load(response)
if not jwks.get("keys"):
    raise SystemExit("JWKS sin claves")

print(f"Discovery: {discovery}")
print(f"Emisor: {issuer}")
print(f"JWKS: {jwks_uri} ({len(jwks['keys'])} claves)")
PY
```
