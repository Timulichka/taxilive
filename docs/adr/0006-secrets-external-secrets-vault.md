# ADR-0006. Управління секретами: External Secrets Operator, Vault у dev і AWS Secrets Manager у prod

- Статус: прийнято
- Дата: 2026-12-18

## Контекст

Чарт `deploy/helm/taxilive` бере конфіденційні параметри (`POSTGRES_PASSWORD`, `JWT_SECRET`) із
Secret `taxilive-secrets` (`existingSecret`). На етапі 3 цей Secret створювався в кластері вручну
командою `kubectl create secret`: його вміст ніде не описаний, не версіонується, а при
перестворенні кластера його треба відновлювати руками. Зберігати значення в Git (навіть у
`values.yaml` окремого середовища) не можна. Етап 4 плану з ЛР1 вимагає описати інфраструктуру
кодом, тому і доставка секретів має бути декларативною.

Розглянуті варіанти:

1. Ручний Secret (як на етапі 3): простий, але не декларативний і не відтворюваний.
2. Sealed Secrets: зашифрований Secret у Git; ключ розшифрування живе в кластері, ротація
   значень вимагає нового коміту, а для prod однаково потрібне окреме сховище.
3. Vault Agent Injector (анотації на подах): секрет потрапляє у файл `/vault/secrets/...`,
   тому довелося б змінити код сервісів, які читають параметри зі змінних середовища.
4. External Secrets Operator (ESO): оператор читає значення із зовнішнього сховища і сам
   створює звичайний Kubernetes Secret; сховище задається окремим об'єктом `SecretStore`.

## Рішення

1. Використовуємо External Secrets Operator. У Git (`taxilive-gitops/envs/dev/external-secrets/`)
   зберігаються лише посилання: `ServiceAccount taxilive-eso`, `SecretStore vault` і
   `ExternalSecret taxilive-secrets`. Argo CD синхронізує їх як третє джерело застосунку
   `taxilive-dev`.
2. Сховище для dev - HashiCorp Vault у кластері minikube (KV v2, запис `secret/taxilive/dev`).
   ESO входить у Vault методом `kubernetes` від імені `taxilive-eso`; роль Vault `taxilive-eso`
   має політику `taxilive-dev-read` лише на читання цього запису.
3. ESO створює Secret з тим самим ім'ям `taxilive-secrets` і тими самими ключами, тому чарт і
   код сервісів не змінюються. Secret належить ExternalSecret (`creationPolicy: Owner`),
   значення перечитуються раз на годину (`refreshInterval: 1h`).
4. Для prod (EKS, описується Terraform на етапі 4) використовується той самий ExternalSecret,
   а `SecretStore` змінюється на провайдер AWS Secrets Manager з доступом через IAM-роль
   сервісного облікового запису (IRSA). Перехід між середовищами - заміна одного об'єкта.
5. Значення в Vault заносяться поза Git (адміністратором або скриптом розгортання кластера);
   у репозиторіях немає ні значень, ні файлів із ними.

## Наслідки

- (+) Секрети описані декларативно і проходять той самий GitOps-процес, що й решта середовища;
  ручний `kubectl create secret` більше не потрібен.
- (+) Ротація: нова версія запису у Vault потрапляє в Secret без коміту в Git; Vault зберігає
  історію версій (KV v2) і журнал доступу.
- (+) Чарт і код не залежать від конкретного сховища: dev (Vault) і prod (AWS Secrets Manager)
  відрізняються лише `SecretStore`.
- (-) Ще два компоненти в кластері (ESO і Vault), які треба оновлювати й моніторити.
- (-) Vault у dev працює в dev-режимі: дані в пам'яті зникають після перезапуску пода, тому
  запис `secret/taxilive/dev` треба заносити заново. Для спільного середовища потрібен Vault
  зі сховищем (Raft) і процедурою unseal.
- (-) Значення секрету після синхронізації все одно лежить у Kubernetes Secret (base64), тому
  доступ до Secret у namespace `taxilive-dev` має бути обмежений RBAC.
