// Короткий навантажувальний прогін k6 (smoke): 10 віртуальних користувачів близько хвилини.
// Кожна ітерація: перевірка готовності, створення поїздки і її скасування, координати водія.
// BASE_URL - адреса шлюзу фронтенду (у кластері http://frontend:8080).
import http from 'k6/http';
import { check, sleep } from 'k6';

const BASE = __ENV.BASE_URL || 'http://localhost:8080';
const params = { headers: { 'Content-Type': 'application/json' } };

export const options = {
  stages: [
    { duration: '15s', target: 10 },
    { duration: '30s', target: 10 },
    { duration: '15s', target: 0 },
  ],
  thresholds: {
    http_req_failed: ['rate<0.01'],
    http_req_duration: ['p(95)<500'],
    checks: ['rate>0.99'],
  },
};

export default function () {
  const ready = http.get(`${BASE}/api/rides/ready`);
  check(ready, { 'rides ready 200': (r) => r.status === 200 });

  const passenger = 1500000000 + __VU * 100000 + __ITER;
  const body = JSON.stringify({
    passenger_id: passenger,
    pickup: { lat: 50.4501, lon: 30.5234 },
    dropoff: { lat: 50.4012, lon: 30.6301 },
  });
  const ride = http.post(`${BASE}/api/rides/rides`, body, params);
  check(ride, { 'ride created 201': (r) => r.status === 201 });
  if (ride.status === 201) {
    const cancel = http.post(
      `${BASE}/api/rides/rides/${ride.json('id')}/status`,
      JSON.stringify({ status: 'cancelled' }),
      params,
    );
    check(cancel, { 'ride cancelled 200': (r) => r.status === 200 });
  }

  const driver = 1600000000 + __VU * 100000 + __ITER;
  const loc = http.post(
    `${BASE}/api/location/drivers/${driver}/location`,
    JSON.stringify({ lat: 50.45, lon: 30.52 }),
    params,
  );
  check(loc, { 'location 201': (r) => r.status === 201 });

  sleep(1);
}
