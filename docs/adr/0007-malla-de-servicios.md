# ADR-0007 — Linkerd para la identidad y autorización entre servicios

**Proyecto:** LogiAndes · **Estado:** aceptada para el laboratorio (validación operativa parcial) · **Fecha:** 2026-12-11

## Contexto

La arquitectura de la Tarea 5 conserva los workers AMQP/SQL en APP A y APP B. En la Tarea 6 se desplegaron siete **interfaces HTTP de demostración** en un nodo K3s (`logi-k8s`, VM 214) con una cuenta de servicio propia para `saga`, `credito`, `despacho`, `facturacion`, `rastreo`, `notificaciones` y `relay`. Estas interfaces HTTP no suponen haber trasladado los workers de la Tarea 5 a Kubernetes.

El control perimetral no basta para impedir tráfico lateral. Se necesita autenticar criptográficamente las cargas y limitar el acceso por identidad, incluso dentro de la red del clúster.

## Decisión

Usar **Linkerd**, con inyección de proxy y mTLS, junto con las CRD `Server`, `MeshTLSAuthentication` y `AuthorizationPolicy`. Se anotó el namespace `logiandes` con `config.linkerd.io/default-inbound-policy=deny`. Las políticas relevantes son:

- `facturacion-http` en el puerto 8080: acceso denegado salvo identidad mTLS del ServiceAccount `logiandes/saga`.
- `saga-http` en el puerto 8080: acceso autorizado a la identidad mTLS `logiandes/waf`.
- El WAF termina TLS de entrada en 8443 y mantiene la comunicación de salida a Saga a través de la malla.

La elección permite definir la autorización por identidad de servicio, sin depender exclusivamente de direcciones IP. Se mantuvo la configuración en YAML dentro de `k8s/tarea6/`.

## Alternativas consideradas

- **Istio:** funcionalmente viable y con mTLS estricto, pero su huella y complejidad de administración eran mayores para un único nodo de laboratorio.
- **Solo NetworkPolicy:** insuficiente para demostrar identidad criptográfica de la carga y autenticación mTLS.

## Evidencia realizada

| Solicitud | Resultado observado |
|---|---|
| SAGA → `facturacion:8080/api/facturacion/status` | HTTP 200 |
| Notificaciones → Facturación | HTTP 403 |
| Pod sin proxy Linkerd → Facturación | HTTP 403 |
| Cliente HTTPS → WAF → Saga | HTTP 200 |

Estos resultados se observaron durante las pruebas funcionales. Posteriormente hubo interrupciones del clúster K3s; **no se afirma disponibilidad continua de la malla**.

## Consecuencias y riesgo residual

- Requiere identidad, políticas por servicio y supervisión de certificados/proxies.
- El entorno de una sola VM K3s en Proxmox anidado sin KVM mostró reinicios de proxies, `PostStartHookError`, sondeos `404` y pérdida temporal de disponibilidad.
- No se ha demostrado resiliencia de la malla ante caída completa del nodo de Kubernetes.
- Los ServiceAccounts no deben emplearse como credenciales compartidas ni suplantarse.

**Referencias:** [Autorización de Linkerd](https://linkerd.io/docs/features/server-policy/); [NIST SP 800-207](https://doi.org/10.6028/NIST.SP.800-207).
