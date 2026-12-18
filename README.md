# TaxiLive

[![CI](https://github.com/Timulichka/taxilive/actions/workflows/ci.yml/badge.svg)](https://github.com/Timulichka/taxilive/actions/workflows/ci.yml)

Сервіс замовлення таксі з відстеженням поїздки в реальному часі.
Навчальний проєкт курсу «Основи DevOps» (варіант 10). Поточний стан - **етап 5, реліз v1.0.0**:
моніторинг (Prometheus, Grafana, Alertmanager, SLO), журнали (Loki) і трейси (OpenTelemetry, Jaeger),
production-розгортання з ручним затвердженням і canary через Argo Rollouts, секрети без ключів у CI.

## Структура

```
services/
  Dockerfile          спільний multi-stage образ Python-сервісів
  user-service/       реєстрація за телефоном, SMS-код, ролі, JWT (FR-1, FR-2)
  ride-service/       статуси поїздки, історія, оцінки (FR-7, FR-10)
  dispatch-service/   водії в радіусі 5 км, послідовна пропозиція (FR-4)
  location-service/   GPS-координати, ETA, WebSocket-трекінг (FR-5, FR-6)
frontend/             React + TypeScript (Vite), Vitest; Dockerfile і nginx.conf (шлюз /api/*)
deploy/helm/taxilive/ Helm-чарт для Kubernetes (Deployment або Rollout, ServiceMonitor, синтетичне навантаження)
deploy/monitoring/    значення чартів платформи, дашборд Grafana, правила SLO і сповіщень, Jaeger
deploy/ansible/       плейбук Ansible, що розгортає платформу спостережуваності та Argo Rollouts
infra/terraform/      Terraform: модулі vpc, eks, rds, secrets, irsa, github-oidc; dev/staging/prod (workspaces)
tests/                API- і E2E-тести стенду (pytest + httpx), навантаження k6
docker-compose.yml    локальне середовище: сервіси, PostgreSQL/PostGIS, Redis, Kafka
docs/
  technical-spec.md   ТЗ
  adr/                архітектурні рішення (ADR-0008 спостережуваність, ADR-0009 production)
  runbooks/           інструкції реагування на сповіщення, відкат, план відновлення
  releases/           примітки до релізів
  api/                OpenAPI-контракти сервісів
scripts/              утиліти (генерація OpenAPI)
.github/              CI, шаблон PR, CODEOWNERS
```

## Запуск у Docker

```bash
cp .env.example .env    # задати POSTGRES_PASSWORD і JWT_SECRET
docker compose up -d --build --wait
curl http://localhost:8080/api/rides/ready
```

Застосунок: http://localhost:8080, API сервісів: `/api/users/`, `/api/rides/`,
`/api/dispatch/`, `/api/location/`. Зупинка: `docker compose down` (з `-v` - разом із даними).

## Розгортання в Kubernetes

Середовище dev оновлюється автоматично (GitOps): CI публікує образи з тегом git SHA і записує
тег у репозиторій [taxilive-gitops](https://github.com/Timulichka/taxilive-gitops), а Argo CD
синхронізує кластер. Ручне встановлення чарту в локальний кластер (minikube):

```bash
minikube addons enable ingress && minikube addons enable metrics-server
kubectl create namespace taxilive-dev
kubectl -n taxilive-dev create secret generic taxilive-secrets \
  --from-literal=POSTGRES_PASSWORD=<пароль> --from-literal=JWT_SECRET=<ключ>
helm upgrade --install taxilive deploy/helm/taxilive -n taxilive-dev \
  --set ingress.tls.enabled=false --set ingress.sslRedirect=false
kubectl -n taxilive-dev get deploy,svc,hpa,ingress
```

Застосунок: http://taxilive.localhost/ (на Windows з драйвером docker - через `minikube tunnel`).

## Локальний запуск без Docker

```bash
cd services/ride-service
python -m venv .venv && . .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
pytest --cov
uvicorn app.main:app --reload
```

```bash
cd frontend
npm ci
npm run lint && npm run test:coverage
npm run dev
```

Конфіденційні параметри - лише у локальному `.env` (див. `.env.example`), він не потрапляє в Git.

## CI

`.github/workflows/ci.yml`: gitleaks → matrix по сервісах (reusable `python-service.yml`: ruff,
pytest + coverage ≥ 70 %, перевірка OpenAPI) → фронтенд (ESLint, tsc, Vitest, build) →
SonarCloud (лише за наявності `SONAR_TOKEN`) → Helm-чарт (`helm lint`, kubeconform) → Terraform
(`fmt -check`, `validate`) → образи (build, Trivy, push у GHCR з гілки `main`) і `docker compose`
(smoke-тест, API- і E2E-тести з `tests/`) → підсумкова перевірка `ci-ok`.
Після злиття в `main` завдання `deploy-dev` оновлює тег образів у `taxilive-gitops`.

## Реліз у production

`.github/workflows/release.yml` запускається тегом `vX.Y.Z` на коміті з `main`:

1. `promote-images` - тег версії для тих самих образів, що пройшли CI (без повторної збірки);
2. `deploy-production` - чекає ручного затвердження в GitHub Environment `production`, потім
   записує версію в `taxilive-gitops/envs/prod/values.yaml`; Argo CD синхронізує `taxilive-prod`,
   а Argo Rollouts виконує canary (50% → аналіз метрик Prometheus → 100% або автоматичний відкат);
3. `github-release` - GitHub Release з примітками з `docs/releases/`.

Доступ до AWS із workflow - лише через OIDC (роль із модуля `infra/terraform/modules/github-oidc`,
змінна `AWS_PROD_ROLE_ARN`), статичних ключів AWS у CI немає.

## Моніторинг

Сервіси віддають `/metrics` (HTTP-метрики і бізнес-метрики `taxilive_*`), пишуть JSON-логи з
`trace_id` і надсилають трейси OpenTelemetry, якщо задано `OTEL_EXPORTER_OTLP_ENDPOINT`. Платформа
(kube-prometheus-stack, Loki, Alloy, Jaeger, Argo Rollouts, дашборд і правила SLO) розгортається
плейбуком `deploy/ansible/platform.yml`. SLO: 99,9% запитів без 5xx і 95% запитів швидше 300 мс;
сповіщення мають посилання на `docs/runbooks/`.

## Статус

Етап 1 плану (ЛР1) виконано: репозиторій, MVP сервісів, CI з покриттям не менше 70 %.
Етап 2 виконано: Docker-образи сервісів і фронтенду, Docker Compose, сканування Trivy і GHCR.
Етап 3 виконано: Helm-чарт, HPA, Ingress з TLS, Redis Pub/Sub у location-service, Argo CD (GitOps).
Етап 4 виконано: Terraform-модулі AWS (VPC, EKS, RDS) з робочими просторами dev/staging/prod,
External Secrets Operator + Vault для секретів dev, API-, E2E- і k6-тести, перевірка Terraform у CI.
Етап 5 виконано: метрики, дашборд, SLO і сповіщення, журнали Loki, трейси Jaeger (платформа через
Ansible), production з ручним затвердженням і canary Argo Rollouts, Secrets Manager + IRSA + OIDC
(Terraform), runbooks і план відновлення, реліз v1.0.0.
