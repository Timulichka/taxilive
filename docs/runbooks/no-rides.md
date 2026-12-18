# У production не створюються поїздки

**Сповіщення:** `TaxiLiveNoRidesCreated` (warning, бізнес-метрика `taxilive_rides_created_total`).

1. Дашборд, ряд "Бізнес-метрики": чи є трафік узагалі (панель "Запитів за секунду").
2. Є трафік, але немає поїздок - помилки `POST /rides` (409 - у пасажира активна поїздка,
   5xx - див. [high-error-rate.md](high-error-rate.md)).
3. Немає трафіку - перевірити Ingress і фронтенд (`kubectl -n taxilive-prod get ingress,pods`),
   у локальному кластері - Deployment `synthetic-load`.
4. Повідомити продуктову команду, якщо причина зовнішня (наприклад, збій SMS-провайдера, і
   пасажири не можуть увійти).
