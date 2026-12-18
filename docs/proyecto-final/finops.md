# Plantilla FinOps

Completar un registro por escenario y período de facturación. Mantener separados el costo cloud estimado del caso y el costo imputado del laboratorio. El caso fija como referencias **USD 8.000 al mes** y **USD 6,50 por 1.000 envíos**. Registrar el denominador real de envíos del período. Los pedidos de k6 representan una carga de laboratorio y se contabilizan por separado. [Supuestos y referencias del caso](../arquitectura.md)

| Entrada | Capacidad mínima | Carga media | Pico 3× |
| --- | --- | --- | --- |
| Período, región y moneda | Por completar | Por completar | Por completar |
| Demanda (envíos y solicitudes por unidad de tiempo) | Volumen mínimo por medir | Demanda habitual por medir | Tres veces la demanda habitual, duración por registrar |
| Réplicas efectivas, vCPU-h y GiB-h | Por medir | Por medir | Por medir durante el pico y descenso |
| Almacenamiento, réplicas, WAL y respaldos en GiB-mes | Por medir | Por medir | Por medir |
| Solicitudes S3, transferencias y egreso por región | Por medir | Por medir | Por medir |
| Logs, métricas y trazas ingeridos y retenidos | Por medir | Por medir | Por medir |
| Licencias, soporte y otros costos compartidos | Por cotizar o atribuir | Por cotizar o atribuir | Por cotizar o atribuir |
| Capacidad local imputada (host, energía y operación) | Por calcular | Por calcular | Por calcular |
| p95, errores y cumplimiento del SLO asociado | Por medir | Referencia histórica de Tarea 7 | Medidos por corrida de Tarea 8, con mezcla de fases |
| Total mensual cloud y costo cloud por 1.000 envíos | Pendiente | Pendiente | Pendiente |
| Costo imputado de la ventana en USD/hora | Pendiente de costo y horas | Pendiente de costo y horas | Pendiente de costo y horas |
| Pedidos confirmados por hora | Por medir | 14.402,84 pedidos/h como tasa normalizada de la sostenida histórica | Ver tasas efectivas de corridas mixtas. 43.200 solicitudes/h es la tasa ofrecida a 12/s |
| USD por 1.000 pedidos confirmados | Pendiente | Pendiente | Pendiente |

Por cada rubro registrar producto, región, moneda, unidad, volumen, precio unitario, fuente, fecha de la cotización y criterio de reparto. Para los períodos de capacidad variable, sumar las horas de carga ordinaria y las horas de pico con sus respectivos consumos. Evitar proyectar una tasa pico a todo el mes sin una hipótesis explícita.

- **Costo por rubro** = cantidad facturable × precio unitario. Aplicar descuentos e impuestos documentados según sus reglas.
- **Total cloud mensual** = suma de rubros cloud del período. Comparar con el presupuesto del caso.
- **Costo cloud por 1.000 envíos** = total cloud del período ÷ envíos del mismo período × 1.000. Con denominador cero dejar sin cálculo.
- **Costo imputado de laboratorio** = fracción documentada de amortización del host, energía, licencias y operación. Reportarlo sin mezclarlo con la factura cloud.
- **USD/hora** = costo atribuible en USD ÷ horas de la misma ventana. **Pedidos/hora** = pedidos confirmados ÷ horas. Para comparar rendimiento de la API usar HTTP 201 con ID válido y mantener una columna separada para pedidos conciliados con SAGA final.
- **USD por 1.000 pedidos** = 1.000 × USD/hora ÷ pedidos/hora. Con demanda cero, dejar el costo unitario sin valor y registrar el costo fijo por hora. Los 14.402,84 pedidos/h de referencia provienen de multiplicar 4,0007896 pedidos/s por 3.600. La prueba real duró 20 minutos. [Resultados de la sostenida](../tarea7/resultados.md)

### Recomendaciones

- Comparar el costo horario en reposo con el costo durante el pico y conservar margen para el nodo único. Revisar retención de logs y trazas usando volumen observado, sin recortar las evidencias necesarias.
- Medir la duración real del pico y la recuperación de réplicas antes de proyectar el mes. Incluir almacenamiento, respaldos, transferencia y costos compartidos.
- Si el costo por mil sube, comparar errores, p95, CPU y backlog antes de aumentar réplicas. Conservar las tarifas con su fuente y fecha.

### Tasas efectivas de la jornada

| Corrida | HTTP 201/s | HTTP 201/h normalizados | Pedidos confirmados en SQL |
| --- | ---: | ---: | ---: |
| 3× interrumpida | 6,2855 | 22.627,62 | 1.984 |
| Validación corta | 7,9932 | 28.775,50 | 1.199 |
| Final | 7,2666 | 26.159,90 | 5.014 |

Las tasas salen de `pedidos_http_201.rate` en el resumen k6. Se multiplican por 3.600 para normalizar cada ventana completa, que incluye fases con distinta intensidad. El total SQL se obtuvo al conciliar efectos de negocio después de la corrida. La tasa exclusiva del pico queda pendiente. [Resultados y procedencia](jornada-tarea8.md)

**Costos reales.** Quedan pendientes facturas o mediciones de energía, amortización y horas imputables al laboratorio. **Estimaciones.** Quedan pendientes cotizaciones y consumos por escenario. Sin esos insumos no se reportan USD/h ni USD por 1.000 pedidos. Los montos del caso son referencias presupuestarias. [Perfiles y ejecución](../../load/README.md)
