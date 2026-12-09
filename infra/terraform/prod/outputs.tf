output "vpc_id" {
  description = "ID of trainee-30246-matinee-vpc-main."
  value       = aws_vpc.main.id
}

output "public_subnet_id" {
  description = "ID of trainee-30246-matinee-subnet-public-a (the server goes here)."
  value       = aws_subnet.public_a.id
}

output "app_security_group_id" {
  description = "ID of trainee-30246-matinee-sg-app."
  value       = aws_security_group.app.id
}
