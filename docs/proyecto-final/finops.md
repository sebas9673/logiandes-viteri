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
| p95, errores y cumplimiento del SLO asociado | Por medir | Por medir | Por medir |
| Total mensual cloud y costo cloud por 1.000 envíos | Pendiente | Pendiente | Pendiente |

Por cada rubro registrar producto, región, moneda, unidad, volumen, precio unitario, fuente, fecha de la cotización y criterio de reparto. Para los períodos de capacidad variable, sumar las horas de carga ordinaria y las horas de pico con sus respectivos consumos. Evitar proyectar una tasa pico a todo el mes sin una hipótesis explícita.

- **Costo por rubro** = cantidad facturable × precio unitario. Aplicar descuentos e impuestos documentados según sus reglas.
- **Total cloud mensual** = suma de rubros cloud del período. Comparar con el presupuesto del caso.
- **Costo cloud por 1.000 envíos** = total cloud del período ÷ envíos del mismo período × 1.000. Con denominador cero dejar sin cálculo.
- **Costo imputado de laboratorio** = fracción documentada de amortización del host, energía, licencias y operación. Reportarlo sin mezclarlo con la factura cloud.

Adjuntar fuentes de consumo, ventanas, cotizaciones y las métricas que justifican cada configuración. El perfil habitual-3× identifica condiciones de prueba para pedidos y queda sin medición definitiva. [Perfiles y ejecución](../../load/README.md)
