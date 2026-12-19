# Resultados de Tarea 7

| Escenario | HTTP 201 | p95 de pedidos (k6) | Réplicas observadas | Estado |
| --- | ---: | ---: | --- | --- |
| Rampa | 1.499 | 35,25 ms | HPA 2→3→2 | Observado |
| Pico | 1.169 | 21,92 ms | HPA 2→3 | Observado |
| Sostenida final de 20 min | 4.801 | 21,5898 ms | Sin registro de réplicas en el resumen | Completada |
| Comparación antes/después del ajuste | PENDIENTE | PENDIENTE | PENDIENTE | Faltan corridas comparables |

Los resúmenes de [rampa](evidencias/t7-rampa-resumen.json) y [pico](evidencias/t7-pico-resumen.json) respaldan los conteos y p95. Las transiciones HPA corresponden a las observaciones reportadas por el operador. El p95 corresponde al POST de pedidos medido en k6. El tiempo de reacción del escalado necesita muestras fechadas de demanda y réplicas.

Se observó anteriormente que KEDA escaló Facturación y Notificaciones de 0 a 2 y luego a 0. Rastreo queda configurado con 1–2 réplicas para reducir el arranque en frío. La validación operativa de Rastreo y de las sondas AMQP, así como las mediciones de tiempo de reacción, están pendientes.

Un incidente de VMware con la VM que aloja Proxmox interrumpió la primera corrida sostenida. La causa exacta de la caída se desconoce. La corrida final completó el perfil sostenido de 20 minutos. [Primera corrida](evidencias/t7-sostenida-resumen.json) · [Resumen final de k6](evidencias/t7-sostenida-final.json)

| Métrica de la sostenida final | Resultado |
| --- | ---: |
| Pedidos HTTP 201 | 4.801 |
| Respuestas HTTP 429 | 0 |
| Respuestas inesperadas de pedidos | 0 |
| Checks exitosos / fallidos | 4.801 / 0 |
| Solicitudes de autenticación | 75 |
| Solicitudes HTTP totales (pedidos y autenticación) | 4.876 |
| Errores HTTP globales | 0 % |
| p95 de pedidos | 21,5898 ms |
| p95 HTTP global | 21,606725 ms |
| Tasa media de pedidos HTTP 201 | 4,0007896 pedidos/s |

Para la comparación antes/después, registrar la configuración efectiva, usar el mismo perfil y ventana y comparar RPS, p95, proporción de pedidos confirmados, 429, errores, CPU, RAM, longitud de colas y réplicas. [Estructura de evidencias](evidencias/README.md)
