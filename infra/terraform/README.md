# Інфраструктура TaxiLive в AWS (Terraform)

Етап 4 плану з ЛР1: інфраструктура описана кодом і розділена на модулі.

```
versions.tf, providers.tf     версії Terraform і провайдерів, бекенд S3 з lock-файлом
locals.tf                     параметри середовищ dev / staging / prod (обираються робочим простором)
main.tf, outputs.tf           кореневий модуль: vpc -> eks -> rds
modules/vpc                   VPC, публічні та приватні підмережі в 2-3 зонах, IGW, NAT
modules/eks                   Amazon EKS, керована група вузлів, OIDC-провайдер для IRSA
modules/rds                   Amazon RDS for PostgreSQL 16, пароль у AWS Secrets Manager
backend/                      файли -backend-config
```

| Параметр | dev | staging | prod |
|---|---|---|---|
| Зони доступності / NAT | 2 / 1 | 2 / 1 | 3 / 3 |
| Вузли EKS (тип, min-desired-max) | t3.medium, 1-2-3 | t3.large, 2-2-4 | m6i.large, 3-3-6 |
| RDS (клас, диск, Multi-AZ) | db.t4g.micro, 20 ГБ, ні | db.t4g.small, 50 ГБ, ні | db.m6g.large, 100 ГБ, так |
| Резервні копії / захист від видалення | 1 день / ні | 7 днів / ні | 14 днів / так |

## Використання

```bash
terraform init -backend-config=backend/<бекенд>.s3.tfbackend
terraform workspace select -or-create=true dev
terraform plan -out=dev.tfplan
```

У простір `default` план не будується (захисна передумова `workspace_guard`).
CI перевіряє код без доступу до AWS: `terraform fmt -check -recursive`, `terraform init -backend=false`,
`terraform validate`. `apply` на цьому етапі не виконується: створення кластера EKS і RDS платне.

Локально план будується проти LocalStack (`backend/localstack.s3.tfbackend` і файл
`localstack_override.tf`, який не потрапляє в Git).
