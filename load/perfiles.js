export const profiles = {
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
  resiliencia: { executor: 'constant-arrival-rate', rate: 4, duration: '6m' },
  'validacion-12': {
    executor: 'ramping-arrival-rate', startRate: 4,
    stages: [
      { duration: '30s', target: 4 },
      { duration: '15s', target: 12 },
      { duration: '60s', target: 12 },
      { duration: '15s', target: 4 },
      { duration: '30s', target: 4 },
    ],
  },
  'habitual-3x': {
    executor: 'ramping-arrival-rate', startRate: 4,
    stages: [
      { duration: '3m', target: 4 },
      { duration: '30s', target: 12 },
      { duration: '4m', target: 12 },
      { duration: '1m', target: 4 },
      { duration: '3m', target: 4 },
    ],
  },
};
