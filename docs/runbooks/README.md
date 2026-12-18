# Runbooks TaxiLive

Інструкції для чергового інженера. Кожне сповіщення Alertmanager має посилання (`runbook_url`)
на відповідний файл.

| Сповіщення | Інструкція |
|---|---|
| TaxiLiveErrorBudgetFastBurn, TaxiLiveErrorBudgetSlowBurn | [high-error-rate.md](high-error-rate.md) |
| TaxiLiveHighLatencyP95 | [high-latency.md](high-latency.md) |
| TaxiLiveServiceDown, TaxiLivePodRestarting | [service-down.md](service-down.md) |
| TaxiLiveNoRidesCreated | [no-rides.md](no-rides.md) |
| Невдалий реліз, ручний відкат | [rollback.md](rollback.md) |
| Втрата середовища або даних | [disaster-recovery.md](disaster-recovery.md) |

Загальний порядок: підтвердити сповіщення в Alertmanager, відкрити дашборд Grafana
"TaxiLive - огляд сервісу" для свого середовища, перевірити, чи був нещодавно реліз
(`kubectl argo rollouts get rollout <сервіс> -n taxilive-prod`), записати хронологію в issue
з міткою `incident`. Після інциденту - короткий постмортем без пошуку винних.
