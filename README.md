# TaxiLive

[![CI](https://github.com/Timulichka/taxilive/actions/workflows/ci.yml/badge.svg)](https://github.com/Timulichka/taxilive/actions/workflows/ci.yml)

Сервіс замовлення таксі з відстеженням поїздки в реальному часі.
Навчальний проєкт курсу «Основи DevOps» (варіант 10). Поточний стан - **етап 2**:
контейнеризація сервісів, Docker Compose, збірка і сканування образів у CI.

## Структура

```
services/
  Dockerfile          спільний multi-stage образ Python-сервісів
  user-service/       реєстрація за телефоном, SMS-код, ролі, JWT (FR-1, FR-2)
  ride-service/       статуси поїздки, історія, оцінки (FR-7, FR-10)
  dispatch-service/   водії в радіусі 5 км, послідовна пропозиція (FR-4)
  location-service/   GPS-координати, ETA, WebSocket-трекінг (FR-5, FR-6)
frontend/             React + TypeScript (Vite), Vitest; Dockerfile і nginx.conf (шлюз /api/*)
deploy/postgres/      скрипт ініціалізації БД для docker compose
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
SonarCloud (лише за наявності `SONAR_TOKEN`) → образи (build, Trivy, push у GHCR з гілки `main`) і
smoke-тест `docker compose` → підсумкова перевірка `ci-ok`.

## Статус

Етап 1 плану (ЛР1) виконано: репозиторій, MVP сервісів, CI з покриттям не менше 70 %.
Етап 2 виконано: Docker-образи сервісів і фронтенду, Docker Compose, сканування Trivy і GHCR.
