# Consumo sostenido del presupuesto de pedidos

La alerta de laboratorio requiere una tasa de error superior a seis veces el presupuesto en **30 min y 6 h**.

1. Verificar tráfico y continuidad de las series. Comparar la distribución HTTP, los percentiles de PostgreSQL y el crecimiento de colas con la última ventana saludable.
2. Correlacionar ejemplos con `trace_id`. Comparar eventos y cambios operativos de Saga, KEDA, RabbitMQ y Patroni.
3. Registrar incidentes de reintento, DLQ y cambios de capacidad. Priorizar ajustes reversibles con el operador y conservar muestras antes y después.
4. Si también se activa la alerta rápida, seguir su procedimiento. Verificar ambas ventanas y el presupuesto restante después de corregir.

[Consumo acelerado](fast-burn.md) · [Configuración y alcance](../README.md)
