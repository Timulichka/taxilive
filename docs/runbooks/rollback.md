# Відкат релізу (NFR-8: до 5 хв)

## Під час canary

Аналіз Argo Rollouts сам перериває розгортання, якщо частка 5xx або p95 нових Pod гірші за пороги.
Ручне переривання:

```bash
kubectl argo rollouts abort <сервіс> -n taxilive-prod     # трафік на стабільну версію
kubectl argo rollouts get rollout <сервіс> -n taxilive-prod
```

## Після завершення розгортання

1. У репозиторії taxilive-gitops: `git revert <коміт "prod: taxilive vX.Y.Z">` і push у `main`
   (або pull request з тим самим вмістом).
2. Argo CD синхронізує `taxilive-prod`, Argo Rollouts розгортає попередній тег (той самий canary
   з аналізом, попередня версія вже перевірена).
3. Перевірити: `kubectl -n argocd get application taxilive-prod` - `Synced/Healthy`, дашборд без
   помилок. Зафіксувати інцидент і причину в issue.

Термінова альтернатива без Git (лише якщо Argo CD недоступний):
`kubectl argo rollouts undo <сервіс> -n taxilive-prod`, потім обов'язково привести Git у відповідність.
