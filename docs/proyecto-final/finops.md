# Plantilla FinOps

Completar un registro por escenario y período de facturación. Mantener separados el costo cloud estimado del caso y el costo imputado del laboratorio. El caso fija como referencias **USD 8.000 al mes** y **USD 6,50 por 1.000 envíos**. Registrar el denominador real de envíos del período. Los pedidos de k6 representan una carga de laboratorio y se contabilizan por separado. [Supuestos y referencias del caso](../arquitectura.md)

| Entrada | Capacidad mínima | Carga media | Pico 3× |
| --- | --- | --- | --- |
| Período, región y moneda | Por completar | Por completar | Por completar |
| Demanda del ensayo final | Volumen mínimo por medir | 4 solicitudes/s ofrecidas durante 180 s al inicio y 180 s al final | 12 solicitudes/s ofrecidas durante 240 s |
| Réplicas efectivas, vCPU-h y GiB-h | Por medir | Por medir | Por medir durante el pico y descenso |
| Almacenamiento, réplicas, WAL y respaldos en GiB-mes | Por medir | Por medir | Por medir |
| Solicitudes S3, transferencias y egreso por región | Por medir | Por medir | Por medir |
| Logs, métricas y trazas ingeridos y retenidos | Por medir | Por medir | Por medir |
| Licencias, soporte y otros costos compartidos | Por cotizar o atribuir | Por cotizar o atribuir | Por cotizar o atribuir |
| Capacidad local imputada (host, energía y operación) | Por calcular | Por calcular | Por calcular |
| p95, errores y cumplimiento del SLO asociado | Por medir | Referencia histórica de Tarea 7 | Medidos por corrida de Tarea 8, con mezcla de fases |
| Total mensual cloud y costo cloud por 1.000 envíos | Pendiente | Pendiente | Pendiente |
| Costo imputado de la ventana en USD/hora | Pendiente de costo y horas | Pendiente de costo y horas | Pendiente de costo y horas |
| HTTP 201 por hora normalizados | Sin medición en reposo | 14.390 en las dos mesetas de la corrida final | 42.825 en la meseta de pico |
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

Las tasas salen de `pedidos_http_201.rate` en el resumen k6. Se multiplican por 3.600 para normalizar cada ventana completa, que incluye fases con distinta intensidad. El total SQL se obtuvo al conciliar efectos de negocio después de la corrida. El desglose por etapa de la corrida final usa la bitácora de pedidos. [Resultados y procedencia](resultados.md#18-de-diciembre-de-2026)

### Carga habitual y pico de la corrida final

| Etapa | Tiempo | Intentos | HTTP 201 | HTTP 201/s | HTTP 201/h normalizados |
| --- | ---: | ---: | ---: | ---: | ---: |
| Habitual inicial | 180 s | 720 | 720 | 4,0000 | 14.400 |
| Habitual posterior | 180 s | 719 | 719 | 3,9944 | 14.380 |
| Habitual combinada | 360 s | 1.439 | 1.439 | 3,9972 | 14.390 |
| Pico | 240 s | 2.866 | 2.855 | 11,8958 | 42.825 |

La tasa usa HTTP 201 divididos por los segundos de cada meseta, con las rampas excluidas. Las dos mesetas habituales se combinan sumando conteos y tiempo. La tasa efectiva en pico fue **2,98×** la habitual combinada. Los 11 errores de la corrida quedaron en la meseta de pico. La tasa por hora normaliza el rendimiento medido durante ventanas de minutos. [Ventanas UTC y método de atribución](resultados.md#tasas-por-etapa-de-la-corrida-final)

### Estimación parcial con precios públicos

Referencia consultada el 18/12/2026 en AWS US East (N. Virginia). EC2 `t3.medium` Linux bajo demanda a **USD 0,0418/h** y EBS gp3 a **USD 0,08/GiB-mes** con rendimiento base. [Tarifa EC2 T3](https://aws.amazon.com/ec2/instance-types/t3/) · [Tarifa EBS gp3 para la región](https://docs.aws.amazon.com/emr/latest/ManagementGuide/emr-plan-storage-compare-volume-types.html)

Supuesto ilustrativo fijo para las tres fases: cinco instancias `t3.medium` y 100 GiB gp3 en total durante 730 horas. El subtotal de cómputo y disco es **USD 0,21996/h** y **USD 160,57 por 730 h**. Quedan fuera créditos de CPU adicionales, balanceo, respaldos, tráfico, observabilidad, impuestos y operación. Antes de presupuestar se debe validar el tamaño y el rendimiento de ese escenario cloud.

| Escenario | HTTP 201/h normalizados | USD/h de referencia | USD por 1.000 HTTP 201 |
| --- | ---: | ---: | ---: |
| Capacidad fija sin pedidos | 0 (supuesto) | 0,21996 | Sin denominador |
| Carga habitual combinada | 14.390 | 0,21996 | 0,01529 |
| Pico ofrecido 3× | 42.825 | 0,21996 | 0,00514 |

El costo unitario combina precios cloud de referencia con rendimiento medido en Proxmox, solo como ejercicio de capacidad fija. La baja del cociente en el pico refleja un denominador mayor. No acredita el mismo rendimiento en EC2 ni una reducción de gasto. Contrastar utilización y margen de memoria antes de reducir capacidad, y medir consumos y retención antes de estimar los rubros omitidos.

**Costos reales del laboratorio.** Pendientes de facturas o mediciones de energía, amortización y horas imputables. Los montos del caso siguen siendo referencias presupuestarias. [Perfiles y ejecución](../../load/README.md)
