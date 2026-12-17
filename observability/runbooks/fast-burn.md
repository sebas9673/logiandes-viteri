# Consumo acelerado del presupuesto de pedidos

La alerta de laboratorio requiere una tasa de error superior a 14,4 veces el presupuesto en **5 min y 1 h**. Abrir el panel de disponibilidad y confirmar que la métrica tiene tráfico y que Prometheus recolecta Saga. Revisar 429, 5xx y los paneles WAF por separado.

1. Revisar eventos, readiness y réplicas de Saga. Comprobar si la métrica de CPU o RPS llegó al máximo de HPA.
2. Usar un `trace_id` de un 5xx de Saga para abrir la traza y revisar la latencia de PostgreSQL. Si el error es previo a Saga, revisar WAF y enrutamiento.
3. Revisar conexiones activas a PostgreSQL, colas listas, pendientes de ACK y DLQ. Evitar aumentar réplicas si el primario ya está saturado.
4. Si sigue activa una carga de prueba, detenerla desde el generador. Comunicar el impacto y escalar al operador responsable. Confirmar que ambas ventanas vuelven bajo el umbral antes de cerrar.

[Configuración y alcance del indicador](../README.md)
