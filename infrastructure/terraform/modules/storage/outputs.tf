output "frontend_bucket_id" {
  value = aws_s3_bucket.frontend.id
}

output "frontend_bucket_arn" {
  value = aws_s3_bucket.frontend.arn
}

output "invoices_bucket_id" {
  value = aws_s3_bucket.invoices.id
}

output "invoices_bucket_arn" {
  value = aws_s3_bucket.invoices.arn
}
