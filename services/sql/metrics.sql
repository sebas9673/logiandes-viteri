-- Ejecutar despues de esperar a que outbox y colas se vacien.
SELECT 'pedidos' indicador, count(*) cantidad FROM logi_t5.pedidos
UNION ALL SELECT 'outbox_pedido_creado',count(*) FROM logi_t5.outbox WHERE routing_key='pedido.creado'
UNION ALL SELECT 'outbox_pedido_creado_publicado',count(*) FROM logi_t5.outbox WHERE routing_key='pedido.creado' AND enviado_en IS NOT NULL
UNION ALL SELECT 'outbox_total_pendiente',count(*) FROM logi_t5.outbox WHERE enviado_en IS NULL
UNION ALL SELECT 'sagas_finales',count(*) FROM logi_t5.sagas WHERE estado IN ('CONFIRMADO','CANCELADO')
UNION ALL SELECT 'sagas_no_finales',count(*) FROM logi_t5.sagas WHERE estado NOT IN ('CONFIRMADO','CANCELADO')
UNION ALL SELECT 'facturas',count(*) FROM logi_t5.facturas
UNION ALL SELECT 'compensaciones_cupo',count(*) FROM logi_t5.saga_transiciones WHERE siguiente='COMPENSANDO_CUPO';
SELECT servicio, count(*) mensajes, count(DISTINCT pedido_id) pedidos_distintos FROM logi_t5.mensajes_procesados GROUP BY servicio ORDER BY servicio;
SELECT pedido_id,count(*) facturas FROM logi_t5.facturas GROUP BY pedido_id HAVING count(*)>1;
SELECT estado,count(*) FROM logi_t5.sagas GROUP BY estado ORDER BY estado;
SELECT anterior,siguiente,count(*) FROM logi_t5.saga_transiciones GROUP BY anterior,siguiente ORDER BY anterior,siguiente;
