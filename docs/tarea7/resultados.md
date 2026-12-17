# Resultados de Tarea 7

| Escenario | HTTP 201 | p95 de pedidos (k6) | Réplicas observadas | Estado |
| --- | ---: | ---: | --- | --- |
| Rampa | 1.499 | 35,25 ms | HPA 2→3→2 | Observado |
| Pico | 1.169 | 21,92 ms | HPA 2→3 | Observado |
| Sostenida de 20 min | PENDIENTE | PENDIENTE | PENDIENTE | Falta el resumen definitivo |
| Comparación antes/después del ajuste | PENDIENTE | PENDIENTE | PENDIENTE | Faltan corridas comparables |

Los resúmenes locales `t7-rampa-resumen.json` y `t7-pico-resumen.json` respaldan los conteos y p95. Las transiciones HPA corresponden a las observaciones reportadas por el operador. El p95 corresponde al POST de pedidos medido en k6. El tiempo de reacción del escalado necesita muestras fechadas de demanda y réplicas.

Se observó anteriormente que KEDA escaló Facturación y Notificaciones de 0 a 2 y luego a 0. Rastreo queda configurado con 1–2 réplicas para reducir el arranque en frío. Su validación operativa y sus tiempos de reacción están pendientes.

Un incidente de VMware con la VM que aloja Proxmox interrumpió la primera corrida sostenida. La causa exacta de la caída se desconoce. Registrar esa corrida como interrumpida y reservar el veredicto de la sostenida para un resumen definitivo.

Para la comparación antes/después, registrar la configuración efectiva, usar el mismo perfil y ventana y comparar RPS, p95, proporción de pedidos confirmados, 429, errores, CPU, RAM, longitud de colas y réplicas. [Estructura de evidencias](evidencias/README.md)
