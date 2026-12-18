# Секрети середовища TaxiLive в AWS Secrets Manager, зашифровані власним ключем KMS (етап 5).
# Terraform створює лише сам секрет і ключ: значення записує оператор поза Terraform
# (aws secretsmanager put-secret-value), тому воно не потрапляє ні в Git, ні у стан Terraform.

resource "aws_kms_key" "secrets" {
  description             = "${var.name}: шифрування секретів застосунку"
  deletion_window_in_days = 30
  enable_key_rotation     = true
}

resource "aws_kms_alias" "secrets" {
  name          = "alias/${var.name}-secrets"
  target_key_id = aws_kms_key.secrets.key_id
}

# Ключі: POSTGRES_PASSWORD, JWT_SECRET (як у Vault для dev, тож ExternalSecret не змінюється)
resource "aws_secretsmanager_secret" "app" {
  name                    = "${var.name}/app"
  description             = "TaxiLive ${var.name}: POSTGRES_PASSWORD, JWT_SECRET"
  kms_key_id              = aws_kms_key.secrets.arn
  recovery_window_in_days = var.recovery_window_days
}

# Автоматична ротація функцією Lambda (шаблон AWS для PostgreSQL), якщо її задано
resource "aws_secretsmanager_secret_rotation" "app" {
  count = var.rotation_lambda_arn == null ? 0 : 1

  secret_id           = aws_secretsmanager_secret.app.id
  rotation_lambda_arn = var.rotation_lambda_arn

  rotation_rules {
    automatically_after_days = var.rotation_days
  }
}
