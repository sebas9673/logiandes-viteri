\set ON_ERROR_STOP on
-- Invocar con psql -v run_id=...; no modifica datos.
WITH lote AS (
    SELECT id, cliente, estado, creado_en
    FROM logi_t5.pedidos
    WHERE cliente ~ ('^T7-' || :'run_id' || '-[0-9]+-[0-9]+$')
       OR cliente = ('PF-SMOKE-' || :'run_id')
)
SELECT l.id, l.cliente, l.estado AS pedido, s.estado AS saga, l.creado_en,
       (SELECT count(*) FROM logi_t5.outbox o WHERE o.pedido_id=l.id AND o.enviado_en IS NULL) AS outbox_pendiente,
       (SELECT count(*) FROM logi_t5.facturas f WHERE f.pedido_id=l.id) AS facturas,
       (SELECT count(*) FROM logi_t5.notificaciones n WHERE n.pedido_id=l.id AND n.tipo='pedido.confirmado') AS notificaciones_confirmadas
FROM lote l LEFT JOIN logi_t5.sagas s ON s.pedido_id=l.id
ORDER BY l.id;
