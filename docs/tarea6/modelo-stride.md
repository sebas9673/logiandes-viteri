# Modelo de amenazas STRIDE — LogiAndes Tarea 6

**Alcance:** navegador/cliente corporativo → HTTPS WAF → API Saga → microservicios HTTP con malla Linkerd; Keycloak emite JWT; workers AMQP/SQL siguen en APP A/B. Los pods K3s son interfaces HTTP de demostración.

| STRIDE | Amenaza y frontera de confianza | Control implementado | Evidencia observada | Riesgo residual |
|---|---|---|---|---|
| **S — Suplantación** | Un pod sin identidad llama a Facturación o un cliente sin credencial llama a Saga | Linkerd mTLS y política por ServiceAccount; autenticación Bearer en Saga | Pod sin proxy → Facturación: **403**; GET protegido de Saga sin Bearer: **401** | Compromiso de credenciales o de una cuenta autorizada sin ensayar |
| **T — Manipulación** | Parámetros SQLi o XSS en el borde; JWT manipulado | ModSecurity OWASP CRS PL1 `On`; firma JWT RS256 y claims | SQLi **403** (regla 942100); XSS **403** (regla 941100). Rechazo de JWT alterado comprobado en pruebas automatizadas locales | Falso positivo CRS pendiente de ajuste; JWT alterado sin ensayar en el clúster |
| **R — Repudio** | El cliente niega solicitudes maliciosas | Auditoría CRS con `request_id`, regla y estado | JSON de auditoría para las pruebas SQLi/XSS | Sin envío a SIEM ni garantía de retención inmutable |
| **I — Revelación de información** | Escucha del tráfico en el borde o entre servicios | TLS externo y mTLS de Linkerd | Conexión HTTPS al WAF: 200; política mTLS rechaza no autorizados | Certificado autofirmado; Keycloak con HTTP en red privada y modo desarrollo |
| **D — Denegación de servicio** | Ráfaga de solicitudes desde una IP | Limitación `limit_req` con `429` | 285 × HTTP 429, p95 1,8009 s; 93 × 200 | 1 × 500 y 1 × 504; no se sostuvo 200 req/s efectivos; clúster sin HA |
| **E — Elevación de privilegios** | Servicio sin permiso llama a Facturación o un cliente con JWT válido intenta acceder sin rol autorizado | AuthorizationPolicy por ServiceAccount; validación de roles JWT en la API | Notificaciones → Facturación: **403**; GET protegido de Saga con JWT real sin rol autorizado: **403**; con `despachador`: **200** | Permisos específicos por operación fuera del alcance de la ruta de demostración |

## Fronteras y decisiones

- **Borde:** el cliente externo no confía en la red interna ni tiene acceso directo a los ClusterIP.
- **Identidad de usuario:** un JWT firmado por Keycloak acredita identidad y rol; su comprobación se hace en la API.
- **Identidad de carga:** mTLS entre proxies Linkerd; `Server` + `MeshTLSAuthentication` + `AuthorizationPolicy` restringen el destino.
- **Datos y mensajería:** los workers existentes de la Tarea 5 no se migraron a Kubernetes en esta fase.

## Revisión Well-Architected: seguridad

Se comprobó HTTPS en el borde, bloqueo y auditoría CRS, limitación con HTTP 429, autorización por identidad mTLS y los códigos 401/403/200 del GET protegido de Saga. Keycloak y el JWKS usan HTTP de laboratorio. Quedan pendientes HTTPS de confianza para Keycloak, renovación automatizada de certificados, validación de ajustes CRS, auditoría centralizada y resiliencia ante la caída del nodo único. [Resultados de las pruebas](resultados-pruebas.md)

**Fuente conceptual:** NIST SP 800-207, Zero Trust Architecture. https://doi.org/10.6028/NIST.SP.800-207
