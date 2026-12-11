# WAF de LogiAndes

El WAF publica HTTPS en `192.168.204.22:30080` y envía las solicitudes a `saga:8080`. El Service de Saga sigue siendo ClusterIP. Nginx termina el TLS del cliente en `8443`, el único puerto que omite el proxy de entrada de Linkerd. La salida del WAF conserva el proxy. El Server de Saga deniega por defecto y su única autorización propia exige la identidad mTLS de `logiandes/waf`. Facturación conserva su política. Limitar el NodePort a la red privada en el perímetro del laboratorio. [Configuración de puertos de Linkerd](https://linkerd.io/docs/features/protocol-detection/)

## 1. Preparar el certificado

Desde la consola de `logi-k8s`, con Bash y en la raíz del repositorio:

```bash
umask 077
TLS_DIR=$(mktemp -d)
openssl req -x509 -newkey rsa:2048 -nodes -days 30 \
  -subj '/CN=192.168.204.22' -addext 'subjectAltName=IP:192.168.204.22' \
  -keyout "$TLS_DIR/tls.key" -out "$TLS_DIR/tls.crt"
kubectl -n logiandes create secret tls waf-tls \
  --cert="$TLS_DIR/tls.crt" --key="$TLS_DIR/tls.key"
```

Las pruebas usan el certificado para verificar la conexión. Para probar desde otra VM, trasladar solo el certificado público por un canal confiable.

## 2. Validar y desplegar en DetectionOnly

Confirmar que Saga tiene `linkerd-proxy` y que no hay otro `Server` con el mismo selector y puerto ni autorizaciones de namespace que permitan acceso adicional.

```bash
kubectl -n logiandes get pods -l app.kubernetes.io/name=saga \
  -o 'custom-columns=POD:.metadata.name,CONTAINERS:.spec.containers[*].name'
kubectl -n logiandes get servers,authorizationpolicies,serverauthorizations
kubectl apply --dry-run=server -k k8s/tarea6/waf/
kubectl apply -k k8s/tarea6/waf/
kubectl -n logiandes rollout status deployment/waf
kubectl -n logiandes get pods -l app.kubernetes.io/name=waf -o wide
kubectl -n logiandes exec deployment/waf -c waf -- nginx -t
```

La imagen de Nginx y CRS está fijada por tag y digest. Conserva las plantillas oficiales de TLS, proxy y ModSecurity. El complemento de configuración solo añade directivas de contexto `http`. El límite es 40 solicitudes/s por IP con ráfaga de 24 y respuesta 429. `externalTrafficPolicy: Local` conserva la IP del cliente al llegar al nodo que aloja el WAF. La inspección CRS queda en nivel 1 de detección y bloqueo. [Imagen oficial de OWASP CRS](https://github.com/coreruleset/modsecurity-crs-docker) · [Límite de solicitudes de Nginx](https://nginx.org/en/docs/http/ngx_http_limit_req_module.html)

## 3. Alternar a bloqueo On

```bash
kubectl apply --dry-run=server -k k8s/tarea6/waf/bloqueo/
kubectl apply -k k8s/tarea6/waf/bloqueo/
kubectl -n logiandes rollout status deployment/waf
kubectl -n logiandes exec deployment/waf -c waf -- printenv MODSEC_RULE_ENGINE
```

Para volver a `DetectionOnly`, aplicar la ruta base y esperar el rollout. En ese modo CRS registra coincidencias sin bloquear. El límite Nginx y la validación JWT de Saga se mantienen en los dos modos.

## 4. Ejecutar sondas y recoger evidencias

Usar solo el laboratorio. Abrir una terminal con los logs para correlacionar la acción del proxy con la auditoría de CRS:

```bash
kubectl -n logiandes logs deployment/waf -c waf --since=1m --follow
```

El acceso registra ruta, acción, estado HTTP, estado del backend y `request_id`. El JSON de auditoría contiene el ID de transacción y los IDs de regla de CRS. Cotejar ambos por el ID, omitiendo alertas ajenas a la sonda. Un `403` de CRS debe mostrar coincidencias de regla y `local_denied`; un `403` de Saga debe mostrar estado del backend `403`. Conservar solo los campos necesarios para evidencias, ya que una alerta puede incluir datos coincidentes de la solicitud.

### Tráfico normal y JWT

```bash
BASE=https://192.168.204.22:30080
CA="$TLS_DIR/tls.crt"
curl --cacert "$CA" --fail --show-error "$BASE/api/saga/status"
curl --cacert "$CA" --silent --show-error --output /dev/null \
  --write-out 'Sin JWT: %{http_code}\n' "$BASE/api/saga/protected"
read -rs -p 'Access token válido de un usuario sin roles autorizados: ' TOKEN
printf '\n'
printf 'Authorization: Bearer %s\n' "$TOKEN" | curl --cacert "$CA" \
  --header @- --silent --show-error --output /dev/null \
  --write-out 'JWT sin rol: %{http_code}\n' "$BASE/api/saga/protected"
unset TOKEN
```

Esperar 200 con identidad `saga`, luego 401 y 403 respectivamente. Para las dos negativas buscar `upstream_status` 401 y 403 en el acceso del WAF.

### Detección y bloqueo de SQLi y XSS

Usar dos archivos de muestras de regresión autorizadas del laboratorio, uno SQLi y otro XSS, con el valor de prueba de un parámetro por archivo. Ejecutar primero en `DetectionOnly` para observar coincidencias y HTTP 200, y después en `On` para obtener HTTP 403. Usar la ruta informativa de Saga para aislar el resultado de CRS de la decisión JWT.

```bash
read -r -p 'Archivo local de la muestra SQLi: ' SQLI
read -r -p 'Archivo local de la muestra XSS: ' XSS
for muestra in "$SQLI" "$XSS"; do
  test -r "$muestra" || break
  curl --cacert "$CA" --get --data-urlencode "q@$muestra" \
    --silent --show-error --output /dev/null \
    --write-out 'Respuesta del WAF: %{http_code}\n' "$BASE/api/saga/status"
done
kubectl -n logiandes logs deployment/waf -c waf --since=5m
```

Registrar una regla de la familia 942 para SQLi y 941 para XSS, la ruta y la acción correlacionada. La coincidencia exacta depende de la muestra. Un 403 por sí solo no acredita una regla CRS.

### Límite por IP y p95

Ejecutar desde una única VM cliente con `hey` ya disponible. La oferta es de hasta 200 solicitudes/s, con 20 workers a 10/s durante 30 s. El rendimiento efectivo depende de la VM y la duración de las respuestas.

```bash
hey -z 30s -c 20 -q 10 -disable-redirects "$BASE/api/saga/status"
```

Registrar solicitudes/s efectivas, respuestas 200 y 429 y el percentil 95 del resumen de latencia. Ese p95 incluye las respuestas 429. Corroborar la acción `rate_limited` en el acceso de Nginx. `hey` no verifica el certificado del servidor. La verificación TLS corresponde a las sondas anteriores con `curl --cacert`. [Opciones de hey](https://github.com/rakyll/hey) · [Transporte TLS de hey](https://github.com/rakyll/hey/blob/master/requester/requester.go)

### Perfil temporal `prueba-carga`

El overlay conserva ModSecurity en `On` y CRS en PL1. Solo para esta prueba reduce el límite a 3 solicitudes/s por IP, ráfaga de 6 y HTTP 429. El contenido nuevo genera otro nombre de ConfigMap y actualiza su referencia en el pod durante el rollout.

```bash
kubectl apply --dry-run=server -k k8s/tarea6/waf/prueba-carga/
kubectl apply -k k8s/tarea6/waf/prueba-carga/
kubectl -n logiandes rollout status deployment/waf

evidencia=$(mktemp -d)
hey -z 30s -c 10 -q 2 -disable-redirects \
  https://192.168.204.22:30080/api/saga/status | tee "$evidencia/hey.txt"
grep -E 'Requests/sec:|95%|\[(200|429)\]' "$evidencia/hey.txt"
kubectl -n logiandes logs deployment/waf -c waf --since=2m > "$evidencia/waf.log"
grep '"action":"rate_limited"' "$evidencia/waf.log" | head
```

Restaurar el perfil de bloqueo original de 40 solicitudes/s y ráfaga de 24:

```bash
kubectl apply -k k8s/tarea6/waf/bloqueo/
kubectl -n logiandes rollout status deployment/waf
```
