# Modelo de amenazas STRIDE — LogiAndes Tarea 6

**Alcance:** navegador/cliente corporativo → HTTPS WAF → API Saga → microservicios HTTP con malla Linkerd; Keycloak emite JWT; workers AMQP/SQL siguen en APP A/B. Los pods K3s son interfaces HTTP de demostración.

| STRIDE | Amenaza y frontera de confianza | Control implementado | Evidencia observada | Riesgo residual |
|---|---|---|---|---|
| **S — Suplantación** | Un pod sin identidad intenta llamar a Facturación | Linkerd mTLS, ServiceAccounts y política deny por identidad | Pod sin proxy → Facturación: **403** | Compromiso de credenciales o cuenta autorizada no ensayado |
| **T — Manipulación** | Payload SQLi o XSS desde el borde; JWT manipulado | ModSecurity OWASP CRS PL1 `On`; firma JWT RS256 y claims | SQLi **403** regla 942100; XSS **403** regla 941100. HTTP 401 real sin token y JWT real de Keycloak emitido; seis pruebas unitarias informadas | Excepciones CRS y vectores no cubiertos; 403/200 no comprobados contra Saga con token real |
| **R — Repudio** | El cliente niega solicitudes maliciosas | Auditoría CRS con `request_id`, regla y estado | JSON de auditoría para las pruebas SQLi/XSS | Sin envío a SIEM ni garantía de retención inmutable |
| **I — Revelación de información** | Escucha del tráfico en el borde o entre servicios | TLS externo y mTLS de Linkerd | Conexión HTTPS al WAF: 200; política mTLS rechaza no autorizados | Certificado autofirmado; Keycloak con HTTP en red privada y modo desarrollo |
| **D — Denegación de servicio** | Ráfaga de solicitudes desde una IP | Limitación `limit_req` con `429` | 285 × HTTP 429, p95 1,8009 s; 93 × 200 | 1 × 500 y 1 × 504; no se sostuvo 200 req/s efectivos; clúster sin HA |
| **E — Elevación de privilegios** | Servicio no autorizado accede a facturación; usuario sin rol intenta operación | AuthorizationPolicy por ServiceAccount; validación de roles JWT en API | Notificaciones → Facturación: **403**; validación local JWT reportada | Token sin rol emitido por Keycloak; falta observar 403 al presentarlo ante Saga |

## Fronteras y decisiones

- **Borde:** el cliente externo no confía en la red interna ni tiene acceso directo a los ClusterIP.
- **Identidad de usuario:** un JWT firmado por Keycloak acredita identidad y rol; su comprobación se hace en la API.
- **Identidad de carga:** mTLS entre proxies Linkerd; `Server` + `MeshTLSAuthentication` + `AuthorizationPolicy` restringen el destino.
- **Datos y mensajería:** los workers existentes de la Tarea 5 no se migraron a Kubernetes en esta fase.

## Revisión Well-Architected: seguridad

**Fortalezas comprobadas:** HTTPS al borde; CRS en bloqueo; registros de reglas; rate limiting con HTTP 429; mTLS y restricciones por identidad. **Limitaciones:** JWT real emitido y 401 sin token comprobado, pero autorización 403/200 pendiente; claves OIDC transmitidas por HTTP de laboratorio; ausencia de observabilidad centralizada; no existe tolerancia a la falla de `logi-k8s` único. **Acciones posteriores:** HTTPS de confianza para Keycloak, renovación automatizada de certificados, validación de JWT real, exclusiones puntuales de CRS con regresión, centralización de auditoría y malla multi-nodo con recursos adecuados.

**Fuente conceptual:** NIST SP 800-207, Zero Trust Architecture. https://doi.org/10.6028/NIST.SP.800-207
