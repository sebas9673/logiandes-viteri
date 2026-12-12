# ADR-0008 — Validación JWT dentro de las API HTTP

**Proyecto:** LogiAndes · **Estado:** implementada y verificada con Keycloak en el laboratorio · **Fecha:** 2026-12-12

## Contexto

El borde HTTPS con Nginx/ModSecurity filtra solicitudes, pero la autorización de usuarios exige validar el token en el destino. Keycloak mantiene el realm `logiandes` y publica un JWKS.

## Decisión

Validar cada Bearer token en la API Python `GET /api/<servicio>/protected`, usando PyJWT con soporte criptográfico y estas condiciones:

- Algoritmo **RS256**, identificado por `kid`, y firma verificada con el JWKS del emisor.
- `iss` exacto: `http://192.168.204.22:30880/realms/logiandes`.
- Saga configura `OIDC_JWKS_URL` con `http://keycloak.logi-auth.svc.cluster.local:8080/realms/logiandes/protocol/openid-connect/certs`. La URL de descarga se configura por separado del emisor validado.
- `aud` debe contener `logi-api`.
- `exp` obligatorio; `nbf` validado cuando exista.
- Roles autorizados de realm: `cliente-corporativo`, `despachador`, `auditor`, extraídos de `realm_access.roles`.
- Credencial ausente, malformada, caducada o inválida: **401**. Token válido sin rol autorizado: **403**.
- `/healthz` y `/api/<servicio>/status` continúan públicos como rutas de demostración.

El cliente web público `logi-web` usa Authorization Code + PKCE S256. `logi-m2m` es confidencial y utiliza Client Credentials. Ambos incorporan la audiencia `logi-api`.

## Alternativas

La validación únicamente en el gateway reduciría código duplicado, pero aumentaría la dependencia de una cabecera confiable propagada entre componentes. En este laboratorio se eligió validación en las API para no eludir la autorización del destino cuando se prueban rutas internas.

## Evidencia y limitaciones

El 12 de diciembre, `GET /api/saga/protected` devolvió **401** sin Bearer, **403** con un JWT válido de Keycloak sin rol autorizado y **200** con un JWT nuevo que incluía `despachador` en `realm_access.roles`. Los tokens se emitieron para `logi-m2m` mediante `client_credentials` con audiencia `logi-api`.

El 403 se debió a que la cuenta de servicio tenía asignado `despachador` pero el alcance efectivo del cliente excluía el rol. Se añadió al scope dedicado `logi-m2m-dedicated` y se conservó `Full scope allowed` desactivado. [Resultados](../tarea6/resultados-pruebas.md) · [Procedimiento de configuración](../../k8s/tarea6/keycloak/README.md#roles-efectivos-de-logi-m2m)

La suite automatizada usa claves RSA y un servidor JWKS local para probar firma, claims y permisos. Esas pruebas también cubren tokens alterados y caducados, variantes sin ensayo en el clúster. [Pruebas locales](../../services/tests/test_api_jwt.py)

## Riesgos aceptados solo en laboratorio

- El emisor OIDC utiliza HTTP por la red privada y `start-dev` con almacenamiento `dev-file`; no es configuración de producción.
- El endpoint `/status` es público por decisión de demostración, no debe exponer datos sensibles.
- En producción deben emplearse HTTPS confiable, persistencia compatible con alta disponibilidad, permisos específicos por operación, rotación de secretos y auditoría de accesos.

**Referencias:** [Keycloak Server Administration Guide](https://www.keycloak.org/docs/26.8.0/server_admin/); [PyJWT](https://pyjwt.readthedocs.io/en/stable/api.html).

## Incidente de disponibilidad (12-12-2026)

El registro `journalctl -u k3s` contiene el apagado: `controller-manager exited: discovery failed for ClusterTrustBundle`, con `TLS handshake timeout` al solicitar `https://127.0.0.1:6444/apis/certificates.k8s.io/v1`. Es el mecanismo inmediato de cierre de K3s; no demuestra por sí solo si la causa subyacente es CPU, Kine, red local u otro componente. El arranque de Keycloak tardó 870,450 segundos, consistentemente con rendimiento muy bajo de la virtualización anidada sin KVM. No se borró ni se reconstruyó la base Kine.
