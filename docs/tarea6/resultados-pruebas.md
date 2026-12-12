# Resultados y trazabilidad — Tarea 6

**Fechas:** 11 y 12 de diciembre de 2026. **Entorno:** Proxmox anidado en VMware, VM 214 Ubuntu/K3s, red privada del laboratorio. No se ejecutaron pruebas sobre terceros.

| N.º | Prueba requerida | Salida observada | Veredicto |
|---|---|---|---|
| 1 | SQLi | `DetectionOnly`: 200 y regla CRS 942100; `On`: 403 | Demostrada |
| 2 | XSS | `DetectionOnly`: 200 y reglas CRS 941100/941110/941160/941390; `On`: 403 | Demostrada |
| 3 | Ráfaga (solicitada 200rps/30s) | `hey` 30,4326 s; 380 solicitudes; 93×200, 285×429, 1×500, 1×504; p95=1,8009 s; 12,4866 req/s efectivos | Limitador demostrado en perfil 3r/s; meta 200rps y estabilidad no demostradas |
| 4 | Sin JWT / JWT inválido | **Sin cabecera Bearer: HTTP 401 real** desde Saga vía `crictl exec`; seis pruebas unitarias reportadas por Codex. Token alterado/caducado: solo prueba local | **401 sin token demostrado**; otras variantes pendientes |
| 5 | Rol insuficiente | **JWT real obtenido de Keycloak**, con emisor y audiencia correctos, `realm_access.roles` ausente. No hubo respuesta real de Saga con ese token | **Emisión demostrada; HTTP 403 y 200 pendientes** |
| 6 | Pod fuera de la malla → Facturación | HTTP 403 | Demostrada |
| 7 | Notificaciones → Facturación | HTTP 403 | Demostrada |

**Control positivo adicional:** SAGA → Facturación: HTTP 200; cliente HTTPS → WAF → Saga: HTTP 200.

## Límites del laboratorio y no extrapolación

- Las siete interfaces HTTP de Kubernetes están diferenciadas de los workers de Tarea 5 que siguen en APP A/B.
- Keycloak se configuró con `logi-web` (Authorization Code + PKCE S256), `logi-m2m` (Client Credentials), roles `cliente-corporativo`, `despachador`, `auditor` y audiencia `logi-api`.
- El 12-12 Keycloak arrancó (`Listening on: http://0.0.0.0:8080`) después de 870,450 segundos; se obtuvo JWT real por conexión directa a su espacio de red con `nsenter`. El NodePort `30880` siguió inaccesible desde la VM y la API de K3s volvió a terminar.
- K3s presentó fallos en `/readyz` y consultas internas lentas de Kine/SQLite. El evento exacto que inició el apagado a las 16:59:42 UTC fue: `controller-manager exited: discovery failed for ClusterTrustBundle` con `TLS handshake timeout` en `https://127.0.0.1:6444/apis/certificates.k8s.io/v1`. No se ha comprobado la causa subyacente y no se atribuye corrupción a la base.
- Los registros aportados tienen evidencia de errores operativos; no se debe declarar plataforma estable en producción.
- El ajuste de falso positivo para la regla 920350 permanece pendiente de validación.

## Repositorio y secretos

Los manifiestos están en `k8s/tarea6/`; el código JWT en `services/logiandes5/api.py`. No incorporar ni subir secretos, certificados privados, archivos `.tar.gz` de imágenes ni credenciales reales. Antes del cierre, incorporar estos ADR y pruebas al repositorio, validar los links y crear el tag `entregable-6` en el commit final elegido por el estudiante.
