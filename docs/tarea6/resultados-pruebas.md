# Resultados y trazabilidad — Tarea 6

**Fechas:** 11 y 12 de diciembre de 2026. **Entorno:** Proxmox anidado en VMware, VM 214 Ubuntu/K3s, red privada del laboratorio. No se ejecutaron pruebas sobre terceros.

| N.º | Prueba requerida | Salida observada | Veredicto |
|---|---|---|---|
| 1 | SQLi | `DetectionOnly`: 200 y regla CRS 942100; `On`: 403 | Demostrada |
| 2 | XSS | `DetectionOnly`: 200 y reglas CRS 941100/941110/941160/941390; `On`: 403 | Demostrada |
| 3 | Ráfaga (solicitada 200rps/30s) | `hey` 30,4326 s; 380 solicitudes; 93×200, 285×429, 1×500, 1×504; p95=1,8009 s; 12,4866 req/s efectivos | Limitador demostrado en perfil 3r/s; meta 200rps y estabilidad no demostradas |
| 4 | GET a Saga sin JWT | HTTP 401 sin cabecera Bearer, observado vía `crictl exec` | Demostrada |
| 5 | GET a Saga con JWT válido de Keycloak sin rol autorizado | HTTP 403 `{"error":"forbidden"}` | Demostrada |
| 6 | Pod fuera de la malla → Facturación | HTTP 403 | Demostrada |
| 7 | Notificaciones → Facturación | HTTP 403 | Demostrada |

**Control positivo adicional:** SAGA → Facturación: HTTP 200; cliente HTTPS → WAF → Saga: HTTP 200.

## Autorización JWT en Saga (12-12-2026)

La prueba real utilizó `GET /api/saga/protected` y tokens del realm `logiandes`, emitidos para `logi-m2m` mediante `client_credentials` con audiencia `logi-api`. El primer token válido obtuvo HTTP 403 porque el rol `despachador`, ya asignado a la cuenta de servicio, faltaba en el alcance efectivo del cliente. Tras añadirlo al scope dedicado y emitir un token nuevo se observó:

```text
ROLES: {'roles': ['despachador']}
HTTP 200 {"service": "saga", "status": "ok"}
```

La [configuración manual de Keycloak](../../k8s/tarea6/keycloak/README.md#roles-efectivos-de-logi-m2m) permite reproducir el ajuste. Las pruebas automatizadas locales cubren, entre otros casos, tokens alterados y caducados. Esas variantes no se ensayaron con Keycloak en el clúster.

## Límites del laboratorio y no extrapolación

- Las siete interfaces HTTP de Kubernetes están diferenciadas de los workers de Tarea 5 que siguen en APP A/B.
- Keycloak se configuró con `logi-web` (Authorization Code + PKCE S256), `logi-m2m` (Client Credentials), roles `cliente-corporativo`, `despachador`, `auditor` y audiencia `logi-api`.
- El 12-12 Keycloak arrancó (`Listening on: http://0.0.0.0:8080`) después de 870,450 segundos. Durante el incidente, el NodePort `30880` no respondió desde la VM y se obtuvo un JWT por conexión directa al espacio de red de Keycloak con `nsenter`. Saga quedó configurada para leer el JWKS por DNS interno y conservar el emisor original.
- K3s presentó fallos en `/readyz` y consultas internas lentas de Kine/SQLite. El evento exacto que inició el apagado a las 16:59:42 UTC fue: `controller-manager exited: discovery failed for ClusterTrustBundle` con `TLS handshake timeout` en `https://127.0.0.1:6444/apis/certificates.k8s.io/v1`. No se ha comprobado la causa subyacente y no se atribuye corrupción a la base.
- El nodo único y la virtualización anidada sin KVM limitan la estabilidad. El WAF utiliza un certificado autofirmado de laboratorio.
- El ajuste de falso positivo para la regla 920350 permanece pendiente de validación.

## Repositorio y secretos

Los manifiestos están en [k8s/tarea6](../../k8s/tarea6/README.md) y el código JWT en [api.py](../../services/logiandes5/api.py). Mantener secretos, claves privadas y credenciales reales fuera de Git. La etiqueta prevista para el commit final de entrega es `entregable-6`.
