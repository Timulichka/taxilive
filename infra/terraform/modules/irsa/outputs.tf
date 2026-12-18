output "role_arn" {
  description = "Значення анотації eks.amazonaws.com/role-arn для ServiceAccount"
  value       = aws_iam_role.this.arn
}
