# Registro de decisiones de arquitectura

El estado distingue la decisión de diseño de su evidencia. La propuesta cloud original y el laboratorio local tienen ámbitos diferentes. Los ADR conservan las decisiones y las adendas históricas.

| ADR | Estado al cierre documental | Evidencia y condición pendiente |
| --- | --- | --- |
| [0001 — Estilo arquitectónico](0001-estilo-arquitectonico.md) | Propuesto como arquitectura objetivo | El laboratorio demuestra servicios y eventos en pedidos. GPS, WMS Oracle y SRI siguen fuera de la integración demostrada. |
| [0002 — Estrategia de recuperación](0002-estrategia-de-recuperacion.md) | Propuesta cloud con mitigaciones ensayadas localmente | Hay failover y PITR de PostgreSQL y una restauración aislada desde MinIO. Queda pendiente comprobar los objetivos de recuperación de la arquitectura cloud. |
| [0003 — Modelo de despliegue](0003-modelo-de-despliegue.md) | Propuesta híbrida vigente con adenda implementada en laboratorio | Tarea 2 verificó failover HTTP. Hay rutas IaC para adoptar o crear la VM 214, validadas estáticamente. Falta el plan real de adopción y la reconstrucción completa. |
| [0004 — Replicación PostgreSQL](0004-modo-de-replicacion.md) | Aceptado y ensayado en laboratorio | Se compararon los modos asíncrono y síncrono. El próximo fallo del primario requiere una réplica sana y elegible. |
| [0005 — Residencia de datos](0005-residencia-de-datos.md) | Aceptado para el laboratorio | MinIO y KES se verificaron localmente, con restauración aislada. Falta evaluación legal, operativa y contractual para producción. |
| [0006 — Coordinación SAGA](0006-coordinacion-saga.md) | Implementado y verificado parcialmente | Hay resultados de muestras pequeñas y de fallos. Queda pendiente la conciliación integral, la reentrega aislada y el drenaje bajo carga. |
| [0007 — Malla Linkerd](0007-malla-de-servicios.md) | Aceptado con validación operativa parcial | Se comprobaron accesos permitidos y denegados por identidad. K3s opera en un nodo. |
| [0008 — JWT](0008-validacion-jwt.md) | Implementado y comprobado en laboratorio | Keycloak y Saga registraron 401, 403 y 200. Tarea 7 confirmó el POST con 201. La prueba de escritura con auditor sigue pendiente. |
| [0009 — WAF y CRS](0009-waf-crs.md) | Aceptado y ensayado en laboratorio | SQLi y XSS devolvieron 403 y el limitador devolvió 429. Persisten la revisión de falsos positivos y la prueba a la tasa solicitada. |
| [0010 — Escalado](0010-estrategia-escalado.md) | Implementado y comprobado parcialmente | Rampa, pico y sostenida de Tarea 7 documentados. Falta el perfil 3× del Proyecto Final, la comparación antes/después y la validación operativa de Rastreo. |
| [0011 — Observabilidad](0011-observabilidad.md) | Implementado y validado localmente | Trazas, logs, alertas y consultas comprobados con herramientas locales. Ingestión, correlación y entrega de alertas en el laboratorio siguen pendientes. |
| [0012 — Reconstrucción y adopción de K3s](0012-reconstruccion-k3s.md) | Implementado y validado estáticamente | Separación de rutas IaC y pipeline de imagen comprobados localmente. Falta revisión con el inventario efectivo y ejecución autorizada. |
