# ADR-0005. Оркестрація в Kubernetes: Helm-чарт і GitOps-доставка через Argo CD

- Статус: прийнято
- Дата: 2026-12-17

## Контекст

Етап 3 плану з ЛР1: застосунок має працювати в Kubernetes з автоматичним масштабуванням,
самовідновленням і оновленням без простою, а кожне злиття в `main` має автоматично
доставлятися в dev-середовище. Образи сервісів уже публікуються в GHCR з тегом git SHA (етап 2).

## Рішення

1. Один Helm-чарт `deploy/helm/taxilive` для всієї системи. Для кожного сервісу: ConfigMap,
   Deployment, Service (ClusterIP); імена Service збігаються з іменами сервісів, тому фронтенд-шлюз
   (`nginx.conf`) і змінна `DEPENDENCIES` працюють без змін, як і в Docker Compose.
2. Проби: `startupProbe` і `livenessProbe` на `/health` (процес живий), `readinessProbe` на `/ready`
   (доступні PostgreSQL, Redis, Kafka). Requests/limits задано для всіх контейнерів, без них не
   працює HPA. Оновлення - RollingUpdate з `maxUnavailable: 0`.
3. Стан: `location-service` переведено на Redis (останні координати + Pub/Sub для WebSocket),
   тому він масштабується HPA за CPU (2-6 реплік). `user-service`, `ride-service` і
   `dispatch-service` поки зберігають дані в пам'яті процесу, тому мають по одній репліці;
   HPA для них з'явиться разом із PostgreSQL. Фронтенд без стану: HPA 2-4.
4. Вхідний трафік: Ingress (`ingress-nginx`) на хості `taxilive.localhost`, TLS-сертифікат видає
   cert-manager (у dev - самопідписаний ClusterIssuer). Збільшено тайм-аути для WebSocket.
5. Дані для dev (PostgreSQL/PostGIS, Redis, Kafka) входять у чарт і вимикаються
   `infra.enabled=false`; у хмарі їх замінять Amazon RDS, ElastiCache і MSK (етап 4).
6. GitOps: окремий репозиторій `taxilive-gitops` зберігає значення середовища і Application
   Argo CD (два джерела: чарт з `taxilive`, значення з `taxilive-gitops`). Завдання CI
   `deploy-dev` після публікації образів записує тег SHA через deploy key з правом запису
   (секрет `GITOPS_DEPLOY_KEY`). Argo CD працює за pull-моделлю з `selfHeal` і `prune`.
7. Секрети не потрапляють у Git: Secret `taxilive-secrets` створюється в кластері окремо,
   на етапі 5 його наповнюватиме External Secrets Operator з AWS Secrets Manager.
8. Dev-середовище - локальний кластер minikube. Кластер Amazon EKS не створюється вручну,
   а описується одразу кодом Terraform на етапі 4, щоб не мати ресурсів поза IaC.

## Наслідки

- (+) Кожне злиття в `main` автоматично оновлює dev без доступу CI до кластера; відкат -
  `git revert` коміту з тегом у `taxilive-gitops`.
- (+) Ручні зміни в кластері (`kubectl scale`, `kubectl rollout undo`) Argo CD повертає до стану
  з Git, тож стан середовища завжди відповідає репозиторію.
- (-) Три сервіси поки не масштабуються горизонтально (стан у пам'яті).
- (-) Проєкт `ingress-nginx` з березня 2026 року не підтримується спільнотою Kubernetes; для
  локального dev він лишається (аддон minikube), а для EKS на етапі 4 потрібно обрати
  контролер Gateway API.
