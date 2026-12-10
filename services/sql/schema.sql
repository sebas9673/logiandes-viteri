-- Tarea 5: objetos nuevos, aislados de las tablas PostgreSQL/Patroni existentes.
CREATE SCHEMA IF NOT EXISTS logi_t5;
CREATE TABLE IF NOT EXISTS logi_t5.pedidos (
  id BIGSERIAL PRIMARY KEY,
  referencia UUID NOT NULL UNIQUE,
  cliente TEXT NOT NULL,
  importe NUMERIC(12,2) NOT NULL CHECK (importe > 0),
  credito_disponible BOOLEAN NOT NULL DEFAULT TRUE,
  vehiculo_disponible BOOLEAN NOT NULL DEFAULT TRUE,
  estado TEXT NOT NULL DEFAULT 'PENDIENTE' CHECK (estado IN ('PENDIENTE','CONFIRMADO','CANCELADO')),
  creado_en TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS logi_t5.sagas (
  pedido_id BIGINT PRIMARY KEY REFERENCES logi_t5.pedidos(id),
  estado TEXT NOT NULL DEFAULT 'NUEVA',
  actualizado_en TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS logi_t5.saga_transiciones (
  id BIGSERIAL PRIMARY KEY,
  pedido_id BIGINT NOT NULL REFERENCES logi_t5.pedidos(id),
  anterior TEXT NOT NULL,
  siguiente TEXT NOT NULL,
  causa TEXT NOT NULL,
  cambiado_en TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS logi_t5.outbox (
  id BIGSERIAL PRIMARY KEY,
  message_id UUID NOT NULL UNIQUE,
  pedido_id BIGINT REFERENCES logi_t5.pedidos(id),
  exchange TEXT NOT NULL,
  routing_key TEXT NOT NULL,
  cuerpo JSONB NOT NULL,
  creado_en TIMESTAMPTZ NOT NULL DEFAULT now(),
  enviado_en TIMESTAMPTZ,
  intentos INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS outbox_pendiente_idx ON logi_t5.outbox(id) WHERE enviado_en IS NULL;
CREATE TABLE IF NOT EXISTS logi_t5.mensajes_procesados (
  servicio TEXT NOT NULL,
  message_id UUID NOT NULL,
  pedido_id BIGINT,
  procesado_en TIMESTAMPTZ NOT NULL DEFAULT now(),
  PRIMARY KEY (servicio, message_id)
);
CREATE INDEX IF NOT EXISTS mensajes_servicio_pedido_idx ON logi_t5.mensajes_procesados(servicio,pedido_id);
CREATE TABLE IF NOT EXISTS logi_t5.reservas_cupo (
  pedido_id BIGINT PRIMARY KEY REFERENCES logi_t5.pedidos(id),
  estado TEXT NOT NULL CHECK (estado IN ('RESERVADO','LIBERADO')),
  actualizado_en TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS logi_t5.asignaciones (
  pedido_id BIGINT PRIMARY KEY REFERENCES logi_t5.pedidos(id),
  vehiculo_id TEXT NOT NULL,
  estado TEXT NOT NULL DEFAULT 'ASIGNADO',
  actualizado_en TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS logi_t5.rastreo_eventos (
  message_id UUID PRIMARY KEY,
  pedido_id BIGINT NOT NULL REFERENCES logi_t5.pedidos(id),
  tipo TEXT NOT NULL,
  registrado_en TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS logi_t5.facturas (
  id BIGSERIAL PRIMARY KEY,
  pedido_id BIGINT NOT NULL UNIQUE REFERENCES logi_t5.pedidos(id),
  numero TEXT NOT NULL UNIQUE,
  emitida_en TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS logi_t5.notificaciones (
  message_id UUID PRIMARY KEY,
  pedido_id BIGINT NOT NULL REFERENCES logi_t5.pedidos(id),
  tipo TEXT NOT NULL,
  registrada_en TIMESTAMPTZ NOT NULL DEFAULT now()
);
