# TaxiLive - технічне завдання (стисло)

> Джерело: лабораторна робота № 1 курсу «Основи DevOps» (варіант 10, Наклицький Т.О., АнД-41).
> Тут зафіксовано базове ТЗ для етапу 1. Повна версія з обґрунтуванням вибору інструментів - у звіті ЛР1.

## 1. Призначення

TaxiLive - сервіс замовлення таксі з відстеженням поїздки в реальному часі (PWA). Пасажир вказує
точки подачі та призначення, бачить попередню вартість, система автоматично підбирає найближчого
вільного водія, а пасажир у реальному часі бачить автомобіль на карті й оновлюваний ETA.

Мета - скоротити час очікування, зробити поїздку прозорою для пасажира та автоматизувати
диспетчеризацію для таксопарку.

## 2. Цільова аудиторія

- пасажири (18-60 років, користувачі смартфонів);
- водії - партнери сервісу;
- диспетчери служби підтримки;
- адміністратори (тарифи, водії, зони, аналітика).

## 3. Основні функції

1. Реєстрація та авторизація за номером телефону з SMS-кодом, профіль.
2. Оформлення замовлення та попередній розрахунок вартості.
3. Автоматичний підбір водія в радіусі подачі.
4. Відстеження поїздки в реальному часі (WebSocket, ETA, статуси).
5. Оплата та електронний чек.
6. Історія, рейтинг, панель диспетчера.

## 4. Функціональні вимоги

| Код | Вимога | Сервіс | Етап 1 |
|---|---|---|---|
| FR-1 | Реєстрація за номером телефону з одноразовим SMS-кодом, видача JWT | user-service | так |
| FR-2 | Ролі: пасажир, водій, диспетчер/адміністратор з різними правами | user-service | так |
| FR-3 | Точки подачі/призначення та попередня вартість | pricing-service | ні |
| FR-4 | Пошук вільних водіїв у радіусі 5 км, пропозиція з тайм-аутом 15 с | dispatch-service | так |
| FR-5 | Передача геопозиції водія кожні 3-5 с | location-service | так |
| FR-6 | Переміщення авто на карті та ETA в реальному часі | location-service | так (MVP) |
| FR-7 | Статуси поїздки та час кожного переходу | ride-service | так |
| FR-8 | Оплата готівкою/карткою, токенізація на боці провайдера | payment-service | ні |
| FR-9 | Електронний чек і push-сповіщення | payment, notification | ні |
| FR-10 | Взаємні оцінки (1-5) та історія поїздок | ride-service | так |
| FR-11 | Диспетчер бачить активні поїздки, ручне призначення/скасування | ride, dispatch | частково |
| FR-12 | Керування тарифами, зонами, коефіцієнтом попиту | pricing-service | ні |

## 5. Нефункціональні вимоги

| Код | Категорія | Вимога |
|---|---|---|
| NFR-1 | Доступність | ≥ 99,9 % на місяць, оновлення без простою |
| NFR-2 | Продуктивність | REST API p95 < 300 мс; координати p95 < 2 с; підбір водія p95 < 30 с |
| NFR-3 | Масштабованість | до 5 000 водіїв онлайн і 20 000 WebSocket-з'єднань |
| NFR-4 | Безпека | лише HTTPS/WSS; JWT 15 хв; секрети не зберігаються в коді |
| NFR-5 | Персональні дані | телефони й геодані не потрапляють у логи |
| NFR-6 | Надійність даних | щоденні резервні копії, RPO ≤ 15 хв, RTO ≤ 1 год |
| NFR-7 | Спостережуваність | метрики, логи, трейси; сповіщення ≤ 5 хв |
| NFR-8 | Доставка | від злиття до staging ≤ 30 хв; відкат ≤ 5 хв |
| NFR-9 | Сумісність | останні Chrome, Firefox, Safari |

## 6. Технологічний стек

- Бекенд: Python 3.12, FastAPI; фронтенд: React + TypeScript (Vite).
- Дані (етап 2+): PostgreSQL 16 + PostGIS, Redis 7 (GEO, Pub/Sub), Apache Kafka.
- Хмара (етап 4+): AWS eu-central-1 (EKS, RDS, ElastiCache, MSK, Secrets Manager).
- CI/CD: GitHub Actions (CI), Argo CD (GitOps CD).

## 7. План реалізації (з ЛР1)

| Етап | Назва | Ключовий артефакт |
|---|---|---|
| 1 | Планування, репозиторій, MVP, CI | Репозиторій із CI на кожен коміт, MVP-сервіси, покриття ≥ 70 % |
| 2 | Контейнеризація | Docker-образи сервісів у реєстрі, Docker Compose |
| 3 | Оркестрація (Kubernetes) | Helm-чарт, dev-середовище з GitOps-доставкою (Argo CD) після кожного злиття в `main` |
| 4 | Автоматизація тестування та IaC | Terraform-модулі AWS (VPC, EKS, RDS, ...), staging, API/E2E/навантажувальні тести |
| 5 | Моніторинг, credentials і production CD | Prometheus/Grafana/Loki, Secrets Manager + External Secrets, canary (Argo Rollouts) |

Порядок і назви етапів відповідають звіту ЛР1 (у попередній редакції цієї таблиці етапи 3 і 4
були переставлені). Уточнення етапу 3: dev-середовище розгортається в локальному кластері
minikube, а кластер Amazon EKS створюється одразу кодом Terraform на етапі 4
(див. `docs/adr/0005-kubernetes-orchestration.md`).

## 8. Що реалізовано на етапі 1

- Монорепозиторій: `services/`, `frontend/`, `docs/`, `.github/`.
- MVP чотирьох сервісів (user, ride, dispatch, location) зі сховищем у пам'яті.
- Контракти API в `docs/api/*.openapi.json`, архітектурні рішення в `docs/adr/`.
- CI у GitHub Actions: gitleaks, ruff, pytest + coverage (≥ 70 %), ESLint, Vitest,
  перевірка актуальності OpenAPI, опційно SonarCloud.
- Конфіденційні параметри - лише в локальному `.env` (шаблон `.env.example`).

## 9. Що реалізовано на етапі 2

- Multi-stage `services/Dockerfile` для чотирьох сервісів: `python:3.12-slim`, користувач без
  прав root (UID 10001), `HEALTHCHECK`; `frontend/Dockerfile`: Vite + `nginx-unprivileged`.
- `docker-compose.yml`: сервіси, фронтенд-шлюз (порт 8080), PostgreSQL 16 + PostGIS,
  Redis 7, Kafka; `healthcheck` і `depends_on: condition: service_healthy`, томи для даних.
- Ендпоінт `/ready` у кожному сервісі (перевірка залежностей зі змінної `DEPENDENCIES`).
- CI: збірка образів, сканування Trivy, публікація в GHCR з тегом git SHA (гілка `main`),
  smoke-тест усього стека через `docker compose up --wait`.
- Інтеграційні тести на Testcontainers перенесено на етап, коли сервіси отримають сховище
  (див. `docs/adr/0004-containerization.md`).

## 10. Що реалізовано на етапі 3

- Helm-чарт `deploy/helm/taxilive`: Deployment і Service кожного сервісу, ConfigMap,
  startup-, liveness- і readiness-проби (`/health`, `/ready`), requests/limits, RollingUpdate
  (`maxSurge: 1`, `maxUnavailable: 0`), обмежений `securityContext` (non-root, read-only FS).
- HPA за CPU для `location-service` (2-6) і фронтенду (2-4), PodDisruptionBudget, Ingress
  (ingress-nginx) із TLS від cert-manager; для dev у чарті є PostgreSQL/PostGIS, Redis і Kafka.
- `location-service` зберігає останні координати в Redis і розсилає оновлення через Redis
  Pub/Sub, тому WebSocket-трекінг працює з будь-якою кількістю реплік. Інші сервіси поки
  мають сховище в пам'яті й працюють в одній репліці до переходу на PostgreSQL.
- GitOps: репозиторій `taxilive-gitops` (значення середовища dev і Application Argo CD);
  завдання CI `deploy-dev` після публікації образів записує тег SHA, Argo CD синхронізує кластер.
- CI: `helm lint` і перевірка відрендерених маніфестів kubeconform у кожному pull request.
- Секрети (`POSTGRES_PASSWORD`, `JWT_SECRET`) зберігаються в Secret кластера, створеному поза Git.

## 11. Що реалізовано на етапі 4

- `infra/terraform`: модулі `vpc` (2-3 зони, публічні й приватні підмережі, NAT), `eks` (кластер,
  керована група вузлів, OIDC для IRSA) і `rds` (PostgreSQL 16, пароль в AWS Secrets Manager);
  середовища dev, staging і prod - робочі простори Terraform з різними параметрами, стан у S3
  з lock-файлом. На цьому етапі лише `plan`: створення EKS і RDS платне, `apply` - після
  погодження бюджету (див. `docs/adr/0007-iac-and-testing.md`).
- Секрети: External Secrets Operator створює Secret `taxilive-secrets` із запису у HashiCorp Vault
  (dev); маніфести в `taxilive-gitops`, рішення - `docs/adr/0006-secrets-external-secrets-vault.md`.
  Це частина етапу 5 (Secrets Manager + External Secrets), виконана раніше; у prod сховищем
  буде AWS Secrets Manager.
- Тести стенду в `tests/`: API-тести кожного сервісу і наскрізний сценарій замовлення поїздки
  (pytest + httpx), короткий прогін k6 з порогами (помилок < 1 %, p95 < 500 мс).
- CI: перевірка Terraform (`fmt -check`, `validate`), API- і E2E-тести на стеку `docker compose`.
- Не реалізовано на цьому етапі: модулі ElastiCache і MSK (Redis і Kafka поки в кластері).
