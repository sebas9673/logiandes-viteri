# ADR-0008 — Validación JWT dentro de las API HTTP

**Proyecto:** LogiAndes · **Estado:** implementada; 401 verificado y token real emitido; pruebas 403/200 pendientes · **Fecha:** 2026-12-12

## Contexto

El borde HTTPS con Nginx/ModSecurity filtra solicitudes, pero la autorización de usuarios exige validar el token en el destino. Keycloak mantiene el realm `logiandes` y publica un JWKS.

## Decisión

Validar cada Bearer token en la API Python `GET /api/<servicio>/protected`, usando PyJWT con soporte criptográfico y estas condiciones:

- Algoritmo **RS256**, identificado por `kid`, y firma verificada con el JWKS del emisor.
- `iss` exacto: `http://192.168.204.22:30880/realms/logiandes`.
- `aud` debe contener `logi-api`.
- `exp` obligatorio; `nbf` validado cuando exista.
- Roles autorizados de realm: `cliente-corporativo`, `despachador`, `auditor`, extraídos de `realm_access.roles`.
- Credencial ausente, malformada, caducada o inválida: **401**. Token válido sin rol autorizado: **403**.
- `/healthz` y `/api/<servicio>/status` continúan públicos como rutas de demostración.

El cliente web público `logi-web` usa Authorization Code + PKCE S256. `logi-m2m` es confidencial y utiliza Client Credentials. Ambos incorporan la audiencia `logi-api`.

## Alternativas

La validación únicamente en el gateway reduciría código duplicado, pero aumentaría la dependencia de una cabecera confiable propagada entre componentes. En este laboratorio se eligió validación en las API para no eludir la autorización del destino cuando se prueban rutas internas.

## Evidencia y limitaciones

Codex informó **seis pruebas automatizadas** con claves RSA y servidor JWKS local, abarcando códigos 200/401/403 y comprobaciones de firma, claims y tiempo. El código está publicado en `services/logiandes5/api.py`. **El 12 de diciembre se observó HTTP 401 real** al invocar `/api/saga/protected` sin cabecera Bearer desde el contenedor Saga mediante `crictl exec`. Se obtuvo además un JWT real de Keycloak por Client Credentials, con emisor `http://192.168.204.22:30880/realms/logiandes`, audiencia `logi-api` y sin `realm_access.roles`. **Siguen pendientes los códigos 403 y 200 con tokens reales**: la API/NodePort K3s perdió disponibilidad y Saga conserva el JWKS enlazado al NodePort `30880`, que no respondió.

## Riesgos aceptados solo en laboratorio

- El emisor OIDC utiliza HTTP por la red privada y `start-dev` con almacenamiento `dev-file`; no es configuración de producción.
- El endpoint `/status` es público por decisión de demostración, no debe exponer datos sensibles.
- En producción deben emplearse HTTPS confiable, persistencia compatible con alta disponibilidad, permisos específicos por operación, rotación de secretos y auditoría de accesos.

**Referencias:** [Keycloak Server Administration Guide](https://www.keycloak.org/docs/26.8.0/server_admin/); [PyJWT](https://pyjwt.readthedocs.io/en/stable/api.html).

## Incidente de disponibilidad (12-12-2026)

El registro `journalctl -u k3s` contiene el apagado: `controller-manager exited: discovery failed for ClusterTrustBundle`, con `TLS handshake timeout` al solicitar `https://127.0.0.1:6444/apis/certificates.k8s.io/v1`. Es el mecanismo inmediato de cierre de K3s; no demuestra por sí solo si la causa subyacente es CPU, Kine, red local u otro componente. El arranque de Keycloak tardó 870,450 segundos, consistentemente con rendimiento muy bajo de la virtualización anidada sin KVM. No se borró ni se reconstruyó la base Kine.
