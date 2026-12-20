# LogiAndes ? Proyecto Final de Arquitectura de Soluciones en Nube

Ramiro Sebasti?n Viteri Tobar Subia ? UDLA ? MASC0003-S4-Tarea2.

El laboratorio integra pedidos autenticados, PostgreSQL, RabbitMQ y observabilidad en cinco VMs Proxmox con un nodo K3s. El host f?sico y el nodo K3s siguen siendo puntos ?nicos de falla.

| Documento | Contenido |
| --- | --- |
| [Arquitectura](docs/proyecto-final/README.md#arquitectura-del-laboratorio) | Cinco VMs, redes y [diagrama C4](docs/diagramas/workspace-proyecto-final.dsl). |
| [Despliegue](deployment/README.md) | Prerrequisitos, IaC, im?genes, secuencia de instalaci?n y reversi?n. |
| [Resultados y evidencias](docs/proyecto-final/resultados.md) | Corridas del 18 y 19 de diciembre, conciliaci?n, resiliencia, certificados y observabilidad. |
| [R?brica](docs/proyecto-final/rubrica.md) | Evidencia y pendientes seg?n la Tabla 3. |
| [Demostraci?n](deployment/demo-20261221.md) | Arranque, t?neles, preflight y pedido hist?rico correlacionado. |
| [FinOps](docs/proyecto-final/finops.md) | Tasas efectivas y costos de referencia. |
| [Antecedentes](docs/antecedentes.md) | Tareas 1?7 y sus evidencias. |

La corrida final 3? registr? 5.014 HTTP 201, 11 errores y 14 descartes. Incumpli? los umbrales de ?xito y descartes. El ensayo s?ncrono de PostgreSQL registr? 573 ACK, cero p?rdidas de ACK y 5,264315 s entre el primer error y el primer ACK recuperado. [Resultados](docs/proyecto-final/resultados.md)
