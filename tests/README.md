# Тести TaxiLive (етап 4)

Модульні тести кожного сервісу лежать у `services/<сервіс>/tests` і запускаються в CI окремо.
Тут - тести працюючого стенду через шлюз фронтенду:

```
api/        API-тести сервісів (pytest + httpx): проби, позитивні й негативні сценарії
e2e/        наскрізний сценарій замовлення поїздки від створення до оцінок
load/       короткий навантажувальний прогін k6 (10 користувачів, ~1 хв, пороги p95 < 500 мс)
```

```bash
python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r tests/requirements.txt
TAXILIVE_URL=http://localhost:8080 pytest tests -v  # docker compose
```

Для кластера minikube: `kubectl -n taxilive-dev port-forward svc/frontend 18080:8080`
і `TAXILIVE_URL=http://127.0.0.1:18080`, або через Ingress: `TAXILIVE_URL=http://127.0.0.1`,
`TAXILIVE_HOST=taxilive.localhost` (з `minikube tunnel`).

k6 у кластері (без встановлення на ПК):

```bash
kubectl -n taxilive-dev run k6-smoke --rm -i --restart=Never --image=grafana/k6 \
  --env=BASE_URL=http://frontend:8080 -- run --quiet - < tests/load/smoke.js
```

У CI завдання `docker compose` піднімає весь стек і запускає `api` та `e2e`.
