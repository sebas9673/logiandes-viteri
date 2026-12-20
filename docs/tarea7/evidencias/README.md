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

## Evidencias históricas versionadas

| Corrida | Resumen k6 | Series k6 |
| --- | --- | --- |
| Rampa | [Resumen](t7-rampa-resumen.json) | [Datos históricos](https://raw.githubusercontent.com/sebas9673/logiandes-viteri/2a688d3b9d7b79a46f20ace15a3d9de16793f3b7/t7-rampa-datos.json) |
| Pico | [Resumen](t7-pico-resumen.json) | [Datos históricos](https://raw.githubusercontent.com/sebas9673/logiandes-viteri/2a688d3b9d7b79a46f20ace15a3d9de16793f3b7/t7-pico-datos.json) |
| Primera sostenida, interrumpida | [Resumen](t7-sostenida-resumen.json) | [Datos históricos](https://raw.githubusercontent.com/sebas9673/logiandes-viteri/2a688d3b9d7b79a46f20ace15a3d9de16793f3b7/t7-sostenida-datos.json) |
| Sostenida final, 20 minutos | [Resumen](t7-sostenida-final.json) | [Datos históricos](https://raw.githubusercontent.com/sebas9673/logiandes-viteri/2a688d3b9d7b79a46f20ace15a3d9de16793f3b7/t7-sostenida-final-datos.json) |

Los enlaces de datos apuntan al commit de `entregable-7`. SHA-256 de las series originales:

| Archivo | SHA-256 |
| --- | --- |
| `t7-rampa-datos.json` | `415e7297083d63a1bfb08cc699c0e7de435d5f03979ab0bf0d62bd8d8f70d72e` |
| `t7-pico-datos.json` | `3bdc6887c689f9b78f81903fc041789f32a1ff14fb5a81dafb8cc19d07aed8b7` |
| `t7-sostenida-datos.json` | `fd1971101cab37230ed6e57a3ae3b90887b76b210f0be9c2c7f96a85b55ca94f` |
| `t7-sostenida-final-datos.json` | `a200c2c80aa8b06f504e511ab07342d9fd2716aeb2dd6722361ae7fbcd1ef0d9` |

El resumen final registra 4.801 pedidos HTTP 201 y 75 solicitudes de autenticación, que suman 4.876 solicitudes HTTP. El p95 de pedidos y el p95 HTTP global se registran por separado. La primera corrida sostenida quedó interrumpida por un incidente de VMware de causa desconocida.
