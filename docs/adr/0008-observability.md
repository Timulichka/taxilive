# ADR-0008. Спостережуваність: Prometheus, Grafana, Alertmanager, Loki, Jaeger; платформа через Ansible

- Статус: прийнято
- Дата: 2026-12-18

## Контекст

NFR-7 з ЛР1 вимагає метрик, структурованих логів і трейсів для кожного сервісу та сповіщень про
інциденти не пізніше ніж через 5 хв. NFR-1 (доступність 99,9%) і NFR-2 (p95 API < 300 мс) мають
стати вимірюваними SLO, а canary-розгортання production (ADR-0009) потребує метрик нової версії.
Обмеження навчального середовища: один вузол minikube (4 vCPU, ~6,6 ГБ пам'яті), без платних
сервісів і без хмари.

## Рішення

1. **Метрики.** Кожен сервіс віддає `/metrics` (`app/observability.py`, prometheus-client):
   `http_requests_total` і гістограма `http_request_duration_seconds` за шаблоном маршруту (не
   за конкретним URL, щоб не роздувати кількість рядів), плюс бізнес-метрики (`taxilive_*`:
   створені й завершені поїздки, відповіді водіїв, координати, ETA, SMS-коди). Prometheus
   знаходить сервіси через `ServiceMonitor` чарту (`observability.serviceMonitor.enabled`).
2. **Стек** - kube-prometheus-stack (Prometheus Operator, Prometheus, Alertmanager, Grafana,
   kube-state-metrics, node-exporter) з коротким зберіганням (2 доби / 1 ГБ) і малими ресурсами.
3. **SLO і сповіщення** - `PrometheusRule taxilive-slo`: recording rules частки помилок і p95,
   багатовіконні burn-rate сповіщення (14,4x за 1 год/5 хв - critical, 6x за 6 год/30 хв -
   warning), p95 > 300 мс, недоступність цілі, перезапуски, відсутність поїздок у prod. Кожне
   сповіщення має `runbook_url` на інструкцію в `docs/runbooks/`.
4. **Логи** - JSON-рядок на запит у stdout (рівень, маршрут, статус, тривалість, `trace_id`),
   без персональних даних (NFR-5). Grafana Alloy читає журнали Pod `taxilive-*` через API
   Kubernetes і пише в Loki (SingleBinary, файлове сховище, 48 год).
5. **Трейси** - OpenTelemetry SDK, експорт OTLP/HTTP у Jaeger v2 (all-in-one, сховище в пам'яті);
   увімкнено, лише якщо задано `OTEL_EXPORTER_OTLP_ENDPOINT`, частка трейсів 20%
   (`parentbased_traceidratio`). Grafana переходить із рядка логу до трейсу за `trace_id`.
6. **Дашборд** "TaxiLive - огляд сервісу": SLO, технічні (RPS, 5xx, p95/p50, CPU, пам'ять) і
   бізнес-метрики (поїздки, підбір водія, координати, оцінки) та журнали; вибір середовища.
7. **Платформа розгортається Ansible** (`deploy/ansible/platform.yml`, kubernetes.core): Helm-
   репозиторії, простори імен, чарти з фіксованими версіями, Jaeger, Argo Rollouts, дашборд і
   правила. Плейбук ідемпотентний (повторний запуск - `changed=0`), перевіряється в CI
   (`--syntax-check`), а Argo CD лишається відповідальним за сам застосунок.

## Наслідки

- Будь-яка зміна платформи (версія чарту, ресурси, правило) проходить pull request і повторний
  запуск плейбука, а не ручні `helm upgrade`.
- У production (EKS) замість файлового Loki і Jaeger у пам'яті - S3 як сховище Loki та
  Elasticsearch/Cassandra або Grafana Tempo для трейсів; Alertmanager отримує канал Telegram
  (токен через ESO). Метрики, правила і дашборд не змінюються.
- Ціна: ~1,5 ГБ пам'яті кластера; за нестачі пам'яті журнали й трейси вимикаються змінними
  `logs_enabled`/`tracing_enabled`, метрики і SLO лишаються.
