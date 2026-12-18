import http from 'k6/http';
import { check } from 'k6';
import { Counter, Trend } from 'k6/metrics';
import { profiles } from '../../load/perfiles.js';

const created = new Counter('pedidos_http_201');
const limited = new Counter('pedidos_http_429');
const errors = new Counter('pedidos_otras_respuestas');
const orderDuration = new Trend('pedidos_duracion_ms', true);
const authAttempts = new Counter('auth_intentos');
const authErrors = new Counter('auth_errores');
const authDuration = new Trend('auth_duracion_ms', true);

const profile = __ENV.PERFIL;
if (!Object.hasOwn(profiles, profile)) throw new Error(`PERFIL debe ser uno de: ${Object.keys(profiles).join(', ')}`);

const clientSecret = __ENV.LOGI_CLIENT_SECRET;
if (!clientSecret) throw new Error('Falta LOGI_CLIENT_SECRET para logi-m2m');
const tokenUrl = 'http://192.168.204.22:30880/realms/logiandes/protocol/openid-connect/token';
const authStatus = http.expectedStatuses(200);
const orderStatus = http.expectedStatuses(201);
const renewalWindowMs = 60_000;

// Cada VU tiene su propia instancia del módulo y de esta caché.
let accessToken;
let expiresAt = 0;

const run = __ENV.RUN_ID;
if (!run || !/^[a-zA-Z0-9-]{1,48}$/.test(run)) throw new Error('Define RUN_ID de 1 a 48 caracteres');
const base = __ENV.WAF_URL || 'https://192.168.204.22:30080';
if (!/^https:\/\/[a-zA-Z0-9.-]+:30080$/.test(base)) throw new Error('Usa el HTTPS privado del WAF en 30080');

const thresholds = { auth_errores: ['count==0'], dropped_iterations: ['count==0'] };
const minSuccess = Number(__ENV.SLO_PEDIDOS_EXITO || '0.999');
if (!Number.isFinite(minSuccess) || minSuccess <= 0 || minSuccess > 1) {
  throw new Error('SLO_PEDIDOS_EXITO debe ser una fracción entre 0 (excluido) y 1');
}
thresholds['checks{flujo:pedidos}'] = [`rate>=${minSuccess}`];
if (__ENV.SLO_PEDIDOS_P95_MS) {
  const p95 = Number(__ENV.SLO_PEDIDOS_P95_MS);
  if (!Number.isFinite(p95) || p95 <= 0) throw new Error('SLO_PEDIDOS_P95_MS debe ser positivo');
  thresholds.pedidos_duracion_ms = [`p(95)<=${p95}`];
}

export const options = {
  tags: { run_id: run, perfil: profile },
  thresholds,
  scenarios: {
    pedidos: { ...profiles[profile], timeUnit: '1s', preAllocatedVUs: 15, maxVUs: 30, gracefulStop: '10s' },
  },
};

function getAccessToken() {
  const startedAt = Date.now();
  if (accessToken && expiresAt - startedAt >= renewalWindowMs) return accessToken;

  authAttempts.add(1);
  authErrors.add(0);
  let response;
  try {
    response = http.post(tokenUrl, {
      grant_type: 'client_credentials',
      client_id: 'logi-m2m',
      client_secret: clientSecret,
    }, {
      headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
      redirects: 0,
      timeout: '5s',
      responseCallback: authStatus,
      tags: { name: 'POST Keycloak token', flujo: 'autenticacion' },
    });
  } catch {
    authErrors.add(1);
    console.error('Keycloak: error de transporte al solicitar el token');
    return null;
  }

  authDuration.add(response.timings.duration);
  if (response.status !== 200) {
    authErrors.add(1);
    console.error(response.status === 0
      ? 'Keycloak: solicitud sin respuesta HTTP'
      : `Keycloak: solicitud de token rechazada (HTTP ${response.status})`);
    return null;
  }

  try {
    const token = response.json();
    if (typeof token.access_token !== 'string' || !token.access_token ||
        !Number.isFinite(token.expires_in) || token.expires_in <= 0) {
      throw new Error('Respuesta OAuth2 incompleta');
    }
    accessToken = token.access_token;
    expiresAt = startedAt + token.expires_in * 1000;
    return accessToken;
  } catch {
    authErrors.add(1);
    console.error('Keycloak: HTTP 200 con respuesta de token inválida');
    return null;
  }
}

export default function () {
  const token = getAccessToken();
  if (!token) {
    check(false, { 'Pedido confirmado': (created) => created }, { flujo: 'pedidos' });
    return;
  }
  const cliente = `T7-${run}-${__VU}-${__ITER}`;
  const body = JSON.stringify({ cliente, importe: 100 });
  const inicioUtc = new Date().toISOString();
  const response = http.post(`${base}/api/pedidos`, body, {
    headers: { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' },
    redirects: 0,
    timeout: '5s',
    responseCallback: orderStatus,
    tags: { name: 'POST /api/pedidos', flujo: 'pedidos' },
  });
  orderDuration.add(response.timings.duration);
  created.add(Number(response.status === 201));
  limited.add(Number(response.status === 429));
  errors.add(Number(response.status !== 201 && response.status !== 429));
  let pedidoId = null;
  if (response.status === 201) {
    try {
      const id = response.json('pedido_id');
      if (Number.isSafeInteger(id) && id > 0) pedidoId = id;
    } catch {
      // La respuesta 201 sin ID válido se registra como confirmación incompleta.
    }
  }
  if (__ENV.RECORD_ORDERS === '1') {
    console.info(JSON.stringify({
      tipo: 'pedido_http', run_id: run, cliente, inicio_utc: inicioUtc,
      fin_utc: new Date().toISOString(), http: response.status, pedido_id: pedidoId,
    }));
  }
  check(pedidoId, { 'Pedido confirmado': (id) => id !== null }, { flujo: 'pedidos' });
}
