# ADR-0009 — Nginx, ModSecurity y OWASP CRS en el borde

**Proyecto:** LogiAndes · **Estado:** aceptada para el laboratorio; pruebas de seguridad ejecutadas · **Fecha:** 2026-12-11

## Contexto y decisión

Establecer una sola entrada HTTPS en `192.168.204.22:30080` mediante Nginx y ModSecurity, con OWASP Core Rule Set 4.31.0 en nivel de paranoia 1. El tráfico se envía a Saga por Linkerd mTLS. Las rutas de los servicios permanecen como ClusterIP. Las claves del certificado se crean como Kubernetes Secret fuera del repositorio.

Se probó primero `DetectionOnly`, se inspeccionó el registro de auditoría y luego se activó `On` mediante el overlay `k8s/tarea6/waf/bloqueo/`.

## Pruebas observadas

| Sonda | Detección | Bloqueo |
|---|---|---|
| SQLi: `q=1' OR '1'='1` | HTTP 200; regla `942100`, puntuación 8 | HTTP 403 |
| XSS: `q=<script>alert(1)</script>` | HTTP 200; reglas `941100`, `941110`, `941160`, `941390`, puntuación 23 | HTTP 403 |

**Falsos positivos / ajustes:** se observó la regla `920350` para `Host` numérico (`192.168.204.22:30080`). También apareció un conjunto de respuestas 403 en una prueba con `hey`. No se demostró que `920350` fuera la única causa ni se aplicó una exclusión definitiva; por tanto, el ajuste de falsos positivos queda pendiente. Para medir el limitador sin interferencia del CRS, se configuró temporalmente `DetectionOnly`.

## Limitación de tasa

- Perfil base: **40 solicitudes/s**, ráfaga de **24**, código HTTP **429**.
- Perfil de medición adaptado al rendimiento de la VM: **3 solicitudes/s**, ráfaga **6**, código **429**, durante unos 30 segundos.
- Ejecución final `hey`: **380 respuestas** (93 HTTP 200, 285 HTTP 429, 1 HTTP 500, 1 HTTP 504), rendimiento efectivo **12,4866 solicitudes/s**, latencia **p95 1,8009 segundos** y duración **30,4326 segundos**.

Esto demuestra la acción de limitación por IP en el perfil reducido; **no acredita una oferta efectiva de 200 solicitudes/s ni estabilidad completa bajo carga**. Tras la prueba se aplicó nuevamente el overlay de bloqueo `On` del perfil base.

## Consecuencias y riesgos

La inspección de solicitudes reduce ataques comunes, pero no sustituye validación de datos, autenticación, control de acceso y monitoreo. La combinación con mTLS limita accesos laterales. El certificado autofirmado es de laboratorio; el riesgo residual incluye falsos positivos aún no ajustados, dos fallos HTTP bajo carga y disponibilidad limitada de Kubernetes.

**Referencias:** [OWASP CRS](https://coreruleset.org/docs/); [NGINX limit_req](https://nginx.org/en/docs/http/ngx_http_limit_req_module.html).
