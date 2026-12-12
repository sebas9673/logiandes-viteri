# Evidencia JWT de Saga — 12 de diciembre de 2026

Transcripción sanitizada aportada por el estudiante para `GET /api/saga/protected`. La solicitud sin cabecera Bearer devolvió HTTP 401. [Registro de resultados](resultados-pruebas.md#autorización-jwt-en-saga-12-12-2026)

## JWT válido sin rol autorizado

```text
azp logi-m2m
aud logi-api
realm_access None
resource_access None

HTTP 403 {"error": "forbidden"}
```

## JWT nuevo después de corregir el alcance

La cuenta de servicio ya tenía asignado `despachador`. Se añadió ese rol al alcance de `logi-m2m-dedicated` con `Full scope allowed` desactivado y se emitió un JWT nuevo mediante `client_credentials`. [Procedimiento de Keycloak](../../k8s/tarea6/keycloak/README.md#roles-efectivos-de-logi-m2m)

```text
ROLES: {'roles': ['despachador']}
HTTP 200 {"service": "saga", "status": "ok"}
```

La prueba específica de escritura con el rol `auditor` sigue pendiente.
