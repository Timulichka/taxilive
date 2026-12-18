# Висока частка помилок 5xx (витрата бюджету помилок)

**Сповіщення:** `TaxiLiveErrorBudgetFastBurn` (critical), `TaxiLiveErrorBudgetSlowBurn` (warning).
SLO: 99,9% запитів без 5xx (NFR-1).

1. Дашборд Grafana, панелі "Частка помилок 5xx" і "Коди відповідей": який сервіс і з якого часу.
2. Чи збігається початок з релізом:
   `kubectl argo rollouts get rollout <сервіс> -n taxilive-prod` - якщо йде canary, перервати:
   `kubectl argo rollouts abort <сервіс> -n taxilive-prod` (трафік повертається на стабільну версію).
3. Журнали: Grafana → Explore → Loki, `{namespace="taxilive-prod", app="<сервіс>"} | json | status >= 500`;
   за `trace_id` відкрити трейс у Jaeger.
4. Залежності: `/ready` сервісу показує стан PostgreSQL, Redis, Kafka
   (`kubectl -n taxilive-prod exec deploy/<сервіс> -- python -c "..."` або через Ingress `/api/<сервіс>/ready`).
5. Якщо причина в новій версії, а canary вже завершився - відкат за [rollback.md](rollback.md).
6. Сповіщення закривається само, коли частка помилок за 5 хв опускається нижче порогу.
