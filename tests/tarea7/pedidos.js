import http from 'k6/http';
import { check } from 'k6';
import { Counter } from 'k6/metrics';

const created = new Counter('pedidos_http_201');
const limited = new Counter('pedidos_http_429');
const errors = new Counter('pedidos_otras_respuestas');

const profiles = {
  rampa: {
    executor: 'ramping-arrival-rate', startRate: 1,
    stages: [{ duration: '2m', target: 3 }, { duration: '3m', target: 8 },
      { duration: '1m', target: 1 }],
  },
  pico: {
    executor: 'ramping-arrival-rate', startRate: 2,
    stages: [{ duration: '1m', target: 2 }, { duration: '15s', target: 10 },
      { duration: '1m', target: 10 }, { duration: '1m', target: 2 }],
  },
  sostenida: { executor: 'constant-arrival-rate', rate: 4, duration: '20m' },
};
const profile = __ENV.PERFIL;
if (!Object.hasOwn(profiles, profile)) throw new Error('PERFIL debe ser rampa, pico o sostenida');

const token = __ENV.LOGI_JWT;
if (!token) throw new Error('Falta LOGI_JWT de un cliente corporativo');
const run = __ENV.RUN_ID;
if (!run || !/^[a-zA-Z0-9-]{1,48}$/.test(run)) throw new Error('Define RUN_ID de 1 a 48 caracteres');
const base = __ENV.WAF_URL || 'https://192.168.204.22:30080';
if (!/^https:\/\/[a-zA-Z0-9.-]+:30080$/.test(base)) throw new Error('Usa el HTTPS privado del WAF en 30080');

export const options = {
  scenarios: {
    pedidos: { ...profiles[profile], timeUnit: '1s', preAllocatedVUs: 15, maxVUs: 30, gracefulStop: '10s' },
  },
};

http.setResponseCallback(http.expectedStatuses(201));

export default function () {
  const body = JSON.stringify({ cliente: `T7-${run}-${__VU}-${__ITER}`, importe: 100 });
  const response = http.post(`${base}/api/pedidos`, body, {
    headers: { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' },
    redirects: 0,
    timeout: '5s',
    tags: { name: 'POST /api/pedidos' },
  });
  created.add(Number(response.status === 201));
  limited.add(Number(response.status === 429));
  errors.add(Number(response.status !== 201 && response.status !== 429));
  check(response, {
    'HTTP 201 y pedido_id': (r) => r.status === 201 && Number.isInteger(r.json('pedido_id')),
  });
}
