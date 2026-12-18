output "role_arn" {
  description = "Значення змінної AWS_PROD_ROLE_ARN у GitHub (для aws-actions/configure-aws-credentials)"
  value       = aws_iam_role.deploy.arn
}
