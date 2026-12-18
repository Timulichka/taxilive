# TaxiLive

[![CI](https://github.com/Timulichka/taxilive/actions/workflows/ci.yml/badge.svg)](https://github.com/Timulichka/taxilive/actions/workflows/ci.yml)

Сервіс замовлення таксі з відстеженням поїздки в реальному часі.
Навчальний проєкт курсу «Основи DevOps» (варіант 10). Поточний стан - **етап 4**:
інфраструктура AWS як код (Terraform), секрети з Vault через External Secrets Operator,
автоматизовані API-, E2E- і навантажувальні тести.

## Структура

```
services/
  Dockerfile          спільний multi-stage образ Python-сервісів
  user-service/       реєстрація за телефоном, SMS-код, ролі, JWT (FR-1, FR-2)
  ride-service/       статуси поїздки, історія, оцінки (FR-7, FR-10)
  dispatch-service/   водії в радіусі 5 км, послідовна пропозиція (FR-4)
  location-service/   GPS-координати, ETA, WebSocket-трекінг (FR-5, FR-6)
frontend/             React + TypeScript (Vite), Vitest; Dockerfile і nginx.conf (шлюз /api/*)
deploy/helm/taxilive/ Helm-чарт для Kubernetes (files/init.sql - ініціалізація БД, і для compose)
infra/terraform/      Terraform: модулі vpc, eks, rds; середовища dev/staging/prod (workspaces)
tests/                API- і E2E-тести стенду (pytest + httpx), навантаження k6
docker-compose.yml    локальне середовище: сервіси, PostgreSQL/PostGIS, Redis, Kafka
docs/
  technical-spec.md   ТЗ
  adr/                архітектурні рішення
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

## Статус

Етап 1 плану (ЛР1) виконано: репозиторій, MVP сервісів, CI з покриттям не менше 70 %.
Етап 2 виконано: Docker-образи сервісів і фронтенду, Docker Compose, сканування Trivy і GHCR.
Етап 3 виконано: Helm-чарт, HPA, Ingress з TLS, Redis Pub/Sub у location-service, Argo CD (GitOps).
Етап 4 виконано: Terraform-модулі AWS (VPC, EKS, RDS) з робочими просторами dev/staging/prod,
External Secrets Operator + Vault для секретів dev, API-, E2E- і k6-тести, перевірка Terraform у CI.
