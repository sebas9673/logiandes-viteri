# Matriz de cumplimiento del Proyecto Final

Rúbrica oficial **MASC0003-S4-Tarea2**, según la transcripción facilitada por el estudiante. Los estados describen la evidencia disponible. La calificación queda a cargo del profesor.

## Rúbrica oficial — 100 puntos

| Criterio | Máximo | Nivel Excelente | Evidencia existente | Evidencia pendiente |
| --- | ---: | --- | --- | --- |
| Resiliencia y seguridad (RDA1) | 20 | Tres fallas con hipótesis, RTO/RPO frente a objetivos, Zero Trust activo y desviaciones explicadas. | **Comprobado en laboratorio en tareas previas.** Failover HTTP y PostgreSQL, y controles JWT, mTLS y WAF. [Failover HTTP](../registro-tarea2.md) · [PostgreSQL](../registro-tarea3.md) · [Zero Trust](../tarea6/resultados-pruebas.md) | Ejecutar los tres ensayos del Proyecto Final — caída de aplicación, primario PostgreSQL y consumidor de Facturación — con hipótesis y marcas UTC. Contrastar RTO/RPO con sus objetivos y explicar desviaciones. Para fallar el primario se requiere una réplica sana y elegible. [Experimentos](../../chaos/README.md) |
| Datos e integración (RDA2) | 20 | Flujo autenticado extremo a extremo, SAGA, traza distribuida, restauración y p95 de datos dentro del SLO. | **Comprobado en tareas previas.** POST autenticado con HTTP 201, flujo SAGA en muestras pequeñas y restauración aislada desde MinIO. **Comprobado en Tarea 8.** Los tres lotes concilian sus HTTP 201 con pedido y SAGA confirmados, factura y notificación. **Validado localmente.** Propagación de trazas e histograma de consultas PostgreSQL. [SAGA](../tarea5/resultados-y-limitaciones.md) · [Restauración](../../storage/EVIDENCIAS.md) · [Observabilidad](../../observability/README.md) | Ejecutar el humo final y vincular pedido, SAGA, factura y notificación a una traza real. Verificar la restauración del respaldo elegido y medir el p95 de datos contra el SLO aplicable. El p95 HTTP de pedidos corresponde a otro indicador. [Humo y restauración](../../chaos/README.md) |
| Escalabilidad y costo (RDA3) | 20 | Escalado de salida y entrada, comparación de carga, réplicas, p95 y errores; costos por capacidad y por mil pedidos. | **Comprobado en laboratorio.** Rampa, pico, sostenida y transiciones HPA/KEDA en Tarea 7. **Comprobado en Tarea 8.** Tres corridas y conciliaciones, con tasas efectivas, p95, errores e iteraciones descartadas. Solo la validación corta cumplió todos sus umbrales. [Jornada](jornada-tarea8.md) [Escalado](../tarea7/resultados.md) · [Perfiles](../../load/README.md) · [FinOps](finops.md) | Medir salida y entrada de API y consumidores con carga habitual y 3×. Correlacionar transiciones de réplicas con p95, errores y rendimiento en ventanas comparables. Completar costos por escenario de capacidad y por 1.000 pedidos con precios y volúmenes verificables. |
| Observabilidad, arquitectura e IaC | 20 | Grafana versionado, alertas de consumo, runbooks, logs correlacionados, reproducibilidad, C4, ADR y Well-Architected sin secretos. | **Comprobado en Tarea 8.** Recepción y resolución de FastBurn y SlowBurn, imagen de Saga activa y correspondencia de Collector y Tempo con Git. [Jornada](jornada-tarea8.md) · **Validado localmente.** Tablero JSON, reglas y runbooks, correlación sintética por `trace_id`, C4, ADR, matriz de riesgos y rutas IaC de VM 214. [Observabilidad](../../observability/README.md) · [C4](../diagramas/workspace-proyecto-final.dsl) · [ADR](../adr/README.md) · [Well-Architected](well-architected.md) · [Despliegue](../../deployment/README.md) | Comprobar ingestión real y enlaces log↔traza. Verificar el plan remoto y cronometrar el procedimiento desde cero. Revisar el diff y los artefactos finales por secretos antes de publicar. |
| Video, defensa y entrega final | 20 | Video de hasta diez minutos, PDF, repositorio y retroalimentación incorporada cuando corresponda. | **Implementado.** Índice documental y trazabilidad de evidencias en el repositorio. [Documentación](README.md) | Verificar video de hasta **10 minutos**, defensa, PDF de hasta **20 páginas sin anexos**, enlaces de entrega y tag obligatorio `proyecto-final`. La revisión entre pares no se realizó y queda pendiente confirmar con el profesor cómo tratar este requisito. Incorporar retroalimentación cuando exista y corresponda. |
| **Total** | **100** | | | |

## Ponderación alternativa del enunciado — 100 %

La ponderación alternativa usa la misma evidencia y divide el cuarto criterio de la rúbrica en dos bloques. La tabla conserva ambas distribuciones para que puedan cotejarse sin convertir puntajes ni aplicarlas simultáneamente.

| Bloque del enunciado | Peso | Correspondencia y alcance |
| --- | ---: | --- |
| Resiliencia y seguridad (RDA1) | 25 % | Primer criterio. Tres fallas, RTO/RPO, Zero Trust y desviaciones. |
| Datos e integración (RDA2) | 25 % | Segundo criterio. Pedido autenticado, SAGA, traza, restauración y p95 de datos. |
| Escalabilidad y costo (RDA3) | 20 % | Tercer criterio. Comparación de carga, escalado y costos por capacidad y por 1.000 pedidos. |
| Observabilidad | 10 % | Cuarto criterio, parte operativa. Tablero versionado, alertas, runbooks y logs correlacionados. |
| Arquitectura e IaC | 10 % | Cuarto criterio, parte de diseño y reproducibilidad. C4, ADR, Well-Architected, IaC y revisión de secretos. |
| Video | 10 % | Quinto criterio. Video y defensa, con requisitos de PDF, repositorio, tag y retroalimentación cuando corresponda. |
| **Total** | **100 %** | |
