# LogiAndes — Proyecto Final de Arquitectura de Soluciones en Nube

Ramiro Sebastián Viteri Tobar Subia · UDLA · MASC0003-S4-Tarea2.

El laboratorio integra pedidos autenticados, PostgreSQL, RabbitMQ y observabilidad en cinco VMs Proxmox con un nodo K3s. El host físico y el nodo K3s siguen siendo puntos únicos de falla.

| Documento | Contenido |
| --- | --- |
| [Arquitectura](docs/proyecto-final/README.md#arquitectura-del-laboratorio) | Cinco VMs, redes y [diagrama C4](docs/diagramas/workspace-proyecto-final.dsl). |
| [Despliegue](deployment/README.md) | Prerrequisitos, IaC, imágenes, secuencia de instalación y reversión. |
| [Resultados y evidencias](docs/proyecto-final/resultados.md) | Corridas del 18 y 19 de diciembre, conciliación, resiliencia, certificados y observabilidad. |
| [Rúbrica](docs/proyecto-final/rubrica.md) | Evidencia y pendientes según la Tabla 3. |
| [Demostración](deployment/demo-20261221.md) | Arranque, túneles, preflight y pedido histórico correlacionado. |
| [FinOps](docs/proyecto-final/finops.md) | Tasas efectivas y costos de referencia. |
| [Antecedentes](docs/antecedentes.md) | Tareas 1–7 y sus evidencias. |

La corrida final 3× registró 5.014 HTTP 201, 11 errores y 14 descartes. Incumplió los umbrales de éxito y descartes. El ensayo síncrono de PostgreSQL registró 573 ACK, cero pérdidas de ACK y 5,264315 s entre el primer error y el primer ACK recuperado. [Resultados](docs/proyecto-final/resultados.md)
