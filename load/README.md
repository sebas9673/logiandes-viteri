# Carga de Tarea 7

El script [pedidos.js](../tests/tarea7/pedidos.js) contiene los perfiles rampa, pico y sostenida. [capturar.sh](../tests/tarea7/capturar.sh) registra muestras del clúster, Prometheus y las colas. Ambos se ejecutan siguiendo la [guía de Tarea 7](../docs/tarea7/README.md).

Los umbrales de laboratorio se documentan en [slo.env.example](slo.env.example). La tasa de confirmación cuenta cada iteración, incluso si la autenticación impide enviar el pedido. La latencia usa solo las peticiones de pedidos que llegaron a emitirse. Los umbrales de corrida no acreditan un SLO mensual. [Criterios de arquitectura](../docs/arquitectura.md)
