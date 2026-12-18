# Сервіс недоступний або перезапускається

**Сповіщення:** `TaxiLiveServiceDown` (critical), `TaxiLivePodRestarting` (warning).

1. `kubectl -n taxilive-prod get pods -o wide` - стан, кількість перезапусків.
2. `kubectl -n taxilive-prod describe pod <pod>` - події: OOMKilled, ImagePullBackOff, невдалі проби.
3. `kubectl -n taxilive-prod logs <pod> --previous` - журнал до падіння.
4. OOMKilled - збільшити `limits.memory`; ImagePullBackOff - перевірити тег у
   `taxilive-gitops/envs/prod/values.yaml` і наявність образу в GHCR; readiness 503 - недоступна
   залежність (поле `checks` у відповіді `/ready`).
5. Секрети: `kubectl -n taxilive-prod get externalsecret,secretstore` - стан `SecretSynced`/`Valid`.
6. Argo CD: застосунок `taxilive-prod` має бути `Synced/Healthy`; ручні зміни в кластері
   скасовуються selfHeal, тому виправлення - лише через Git.
