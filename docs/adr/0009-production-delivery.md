# ADR-0009. Production: ручне затвердження, canary через Argo Rollouts, секрети і доступ без ключів

- Статус: прийнято
- Дата: 2026-12-18

## Контекст

Етап 5 плану з ЛР1: реліз v1.0.0 у production з контрольованим розгортанням, без секретів у коді
та змінних CI, з можливістю відкату за 5 хв (NFR-8). Реального облікового запису AWS у проєкті
немає (умова курсу - жодних витрат), тому хмарна частина описується кодом і перевіряється
`terraform plan`, а сам процес розгортання відпрацьовано в локальному кластері.

## Рішення

1. **Реліз = тег `vX.Y.Z` на коміті з `main`.** Workflow `release.yml` не збирає нові образи, а
   присвоює тег версії вже перевіреним у CI образам (`docker buildx imagetools create`): у prod
   потрапляє той самий digest, що пройшов тести і Trivy.
2. **Ручне затвердження.** Завдання `deploy-production` прив'язане до GitHub Environment
   `production` з обов'язковим рецензентом і дозволом лише для тегів `v*`. Після Approve воно
   записує версію в `taxilive-gitops/envs/prod/values.yaml` (deploy key), далі - pull-модель
   Argo CD (застосунок `taxilive-prod`).
3. **Canary.** У prod Python-сервіси розгортаються як `Rollout` Argo Rollouts: 50% Pod нової
   версії, пауза 60 с, аналіз `AnalysisTemplate taxilive-canary` за метриками Prometheus лише
   нових Pod (мітка `rollouts-pod-template-hash`): частка відповідей без 5xx не менше 99% і p95
   не більше 300 мс, 4 вимірювання з інтервалом 30 с. Невдалий аналіз - автоматичний відкат на
   стабільну версію (abort), успішний - 100%.
4. **Секрети.** Схема з ADR-0006 зберігається: `ExternalSecret taxilive-secrets` не змінюється між
   середовищами. Локальний prod читає окремий запис Vault `secret/taxilive/prod` власною роллю
   `taxilive-eso-prod`; у хмарі - `SecretStore` провайдера `aws` (Secrets Manager, ключ KMS з
   ротацією, модуль `secrets`), а ServiceAccount `taxilive-eso` отримує роль через IRSA (модуль
   `irsa`, право лише на один секрет).
5. **Доступ CI до AWS без статичних ключів** - OIDC-провайдер GitHub і роль, довірена лише
   `repo:Timulichka/taxilive:environment:production` (модуль `github-oidc`); у workflow крок
   `aws-actions/configure-aws-credentials` виконується, лише коли задано змінну
   `AWS_PROD_ROLE_ARN`. Єдиний секрет у CI - deploy key GitOps (і за бажанням токен SonarCloud).
6. **Production-кластер** - робочий простір `prod` Terraform (3 зони, NAT на кожну зону, EKS
   m6i.large x3, RDS Multi-AZ із захистом від видалення); у межах курсу - лише `terraform plan`.

## Наслідки

- Відкат: `kubectl argo rollouts abort/undo` або `git revert` коміту версії в taxilive-gitops
  (`docs/runbooks/rollback.md`), обидва варіанти вкладаються у 5 хв.
- Без засобу керування трафіком canary ділить запити пропорційно кількості Pod; у хмарі ваги
  можна задавати точно через AWS Load Balancer Controller або NGINX Ingress.
- Сервіси поки зберігають стан у пам'яті Pod, тому під час canary частина запитів до чужої
  репліки отримує 404/409 (не 5xx); перенесення стану в PostgreSQL/Redis прибирає цей ефект.
