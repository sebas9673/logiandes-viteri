# Documentación del Proyecto Final

| Nivel de evidencia | Alcance |
| --- | --- |
| **Implementado** | Artefacto versionado y procedimiento definido. |
| **Validado localmente** | Herramientas estáticas, pruebas unitarias o ensayos sintéticos ejecutados fuera del laboratorio. |
| **Comprobado en laboratorio** | Observación de una corrida real documentada, con su configuración y alcance. |
| **Pendiente** | Falta evidencia comparable, verificación operativa o una decisión por confirmar. |

El C4 reúne las vistas de contexto, contenedores y despliegue de las cinco VMs del laboratorio. Los sistemas externos pendientes se identifican en el contexto. Los componentes preparados de observabilidad se señalan en el modelo. Las modalidades Docker y KEDA de los consumidores representan etapas de un traslado controlado. La plantilla de VM 214 declara vmbr0 y vmbr21. El inventario completo y el plan remoto de adopción siguen pendientes. [C4 del Proyecto Final](../diagramas/workspace-proyecto-final.dsl) · [Notación y vista de despliegue](https://docs.structurizr.com/dsl/cookbook/deployment-view/)

- [Orden de despliegue, prerrequisitos y reversión](../../deployment/README.md)
- [Experimentos, conciliación y prueba de humo](../../chaos/README.md)
- [Próxima ventana de ensayos desde PowerShell](../../chaos/ventana-powershell.md)
- [Índice ADR y estado de decisiones](../adr/README.md)
- [Matriz de riesgos Well-Architected](well-architected.md)
- [Matriz de cumplimiento del Proyecto Final](rubrica.md)
- [FinOps y tasas efectivas](finops.md)
- [Jornada del 18/12: carga, conciliación, alertas, métricas SQL y traza](resultados.md#18-de-diciembre-de-2026)
- [Cierre técnico del 19/12: resiliencia, auditoría y evidencias](resultados.md#19-de-diciembre-de-2026)
- [Arranque y grabación del 21/12](../../deployment/demo-20261221.md)
- [Antecedentes y evidencias de las Tareas 1–7](../antecedentes.md)

## Arquitectura del laboratorio

Cinco VMs sobre un único host Proxmox con KVM. K3s también opera en un solo nodo. Las redes privadas de aplicación son `vmbr11` y `vmbr12`. `vmbr21` conecta el plano de datos y `vmbr0` da acceso a la red del laboratorio.

| VM | Rol |
| --- | --- |
| 210 · APP A | HTTP, PostgreSQL/Patroni, etcd, RabbitMQ, MinIO y procesos Docker de relay, SAGA, Crédito y Despacho. Primario PostgreSQL observado el 19/12. |
| 211 · APP B | HTTP, PostgreSQL/Patroni, etcd, RabbitMQ, MinIO y construcción de imágenes Docker. Réplica síncrona observada el 19/12, con lag 0. |
| 212 · LB | HAProxy para HTTP y PostgreSQL, y tercer nodo RabbitMQ. |
| 213 · Bastión | Acceso SSH, etcd, Vault y KES. |
| 214 · K3s | Linkerd, Keycloak, WAF, Saga, consumidores de Facturación, Rastreo y Notificaciones, y observabilidad. Redes `vmbr0` y `vmbr21`. |

El WAF envía pedidos autenticados a Saga. PostgreSQL persiste pedido, SAGA y Outbox en una transacción. El relay publica en RabbitMQ y los consumidores completan los efectos de negocio. [Diagrama C4 de contexto, contenedores y despliegue](../diagramas/workspace-proyecto-final.dsl) · [Decisiones](../adr/README.md) · [Well-Architected](../proyecto-final/well-architected.md)
