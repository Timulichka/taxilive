# p95 затримки понад 300 мс

**Сповіщення:** `TaxiLiveHighLatencyP95` (warning). SLO: 95% запитів API швидше 300 мс (NFR-2).

1. Дашборд: "Затримка p95 / p50" за сервісами, "CPU Pod", "Пам'ять Pod".
2. Обмеження ресурсів: `kubectl -n taxilive-prod top pods`; якщо CPU впирається в limit -
   збільшити `resources` або кількість реплік (HPA) через pull request у taxilive-gitops.
3. Повільні маршрути: Jaeger, сервіс → сортування за тривалістю; у логах поле `duration_ms`.
4. Перевірити залежності (PostgreSQL, Redis): затримка мережі, кількість з'єднань.
5. Якщо погіршення почалося з релізу - відкат за [rollback.md](rollback.md).
