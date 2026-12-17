# Evidencias de Tarea 7

Guardar cada corrida bajo `~/t7-evidencias/<RUN_ID>/` con el nombre del perfil, etapa antes/después, hora UTC, revisión de Git, configuración efectiva y resultado final. Mantener los archivos originales fuera de Git hasta revisarlos y sanearlos.

| Archivo de una corrida | Contenido |
| --- | --- |
| `k6-<perfil>-resumen.json` | Resumen de autenticación, pedidos, HTTP 201/429, errores, p95 e iteraciones descartadas. |
| `k6-<perfil>-datos.json` | Series k6 con las etiquetas `run_id` y `perfil`. |
| `muestras/<UTC>.k8s.txt` | HPA, KEDA, Deployments, pods, CPU y RAM. |
| `muestras/<UTC>.colas.txt` | Mensajes listos, sin ACK y número de consumidores. |
| `muestras/<UTC>.{rps,p95,http,errores}.json` | Consultas Prometheus de Saga. Los archivos `.err` registran fallos de consulta. |

Una captura incompleta conserva su condición de incompleta. Excluir credenciales, JWT y secretos de cualquier evidencia publicada. [Resultados y pendientes](../resultados.md)

## Evidencia de la sostenida final

El [resumen de la corrida final de 20 minutos](../../../t7-sostenida-final.json) registra 4.801 pedidos HTTP 201 y 75 solicitudes de autenticación, que suman 4.876 solicitudes HTTP. El p95 de pedidos y el p95 HTTP global se registran por separado. La primera corrida sostenida quedó interrumpida por un incidente de VMware de causa desconocida.
