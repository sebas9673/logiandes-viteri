# Perfiles de carga de LogiAndes

[perfiles.js](perfiles.js) concentra las tasas y duraciones que usa [pedidos.js](../tests/tarea7/pedidos.js). [capturar.sh](../tests/tarea7/capturar.sh) registra muestras del clúster, Prometheus y las colas. Se conservan los perfiles medidos de rampa, pico y sostenida de la [guía de Tarea 7](../docs/tarea7/README.md).

El perfil `habitual-3x` está preparado para un experimento nuevo. Toma 4 pedidos/s como línea base de laboratorio y configura 12 solicitudes/s como pico ofrecido. Medir la tasa efectiva de HTTP 201 y seguir capturando después de terminar la carga para observar el descenso. [Experimentos de escalado y conciliación](../chaos/README.md#6-escalado-de-api-y-consumidores)

Los umbrales de laboratorio se documentan en [slo.env.example](slo.env.example). La tasa de confirmación cuenta cada iteración, incluso si la autenticación impide enviar el pedido. La latencia usa solo las peticiones de pedidos que llegaron a emitirse. Los umbrales de corrida no acreditan un SLO mensual. [Criterios de arquitectura](../docs/arquitectura.md)
