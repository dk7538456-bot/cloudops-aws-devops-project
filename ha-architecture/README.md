# Multi-AZ web service lab

This separate Terraform example demonstrates the Amazon CSA guide's high-availability project topics: a VPC, public and private subnets across two Availability Zones, an internet-facing Application Load Balancer, private EC2 instances in an Auto Scaling group, health checks, CPU-based scaling, and Systems Manager access without inbound SSH.

## Architecture

Internet -> public ALB (two public subnets) -> private EC2 Auto Scaling group (two private subnets)
Each AZ has its own NAT Gateway so private instances can install packages and reach AWS services. The app security group accepts port 8080 only from the ALB security group. The ALB health check uses /health.

## Cost and safety

This is a learning deployment and creates chargeable resources, including two NAT Gateways, two public IPv4 addresses, an ALB, and EC2 instances. Check current regional pricing and your account limits before applying. Restrict \`allowed_http_cidrs\` to your own public IP /32 for a personal demo. HTTP is used to keep the lab focused; do not serve sensitive data. No resources are created until you run Terraform apply.

## Deploy

From this directory, with Terraform and AWS CLI configured for the intended account:

\`\`\`sh
terraform init
terraform fmt -check
terraform validate
terraform plan -out=tfplan
terraform apply tfplan
\`\`\`

Set the region and, preferably, your own source IP:

\`\`\`sh
terraform apply -var='aws_region=ap-south-1' -var='allowed_http_cidrs=["YOUR.PUBLIC.IP/32"]'
\`\`\`

Open the \`alb_url\` output. Refresh the page and observe the response from instances in the target group. In the EC2 console, confirm the instances span two AZs and are in private subnets. In Target Groups, verify both targets become healthy. To observe scaling, generate authorized test traffic and inspect the Auto Scaling activity history and CloudWatch metrics.

## Troubleshooting prompts

- ALB returns 503: check target health, \`/health\`, service logs, app SG inbound source, and instance boot logs.
- Target remains unhealthy: use Systems Manager Session Manager to inspect \`systemctl status csa-demo\` and \`journalctl -u csa-demo\`.
- Instance cannot install Python: inspect private route tables and NAT Gateway state.
- ALB is unreachable: check listener, ALB SG source CIDR, public subnet route to the Internet Gateway, and subnet mapping.

## Clean up

\`\`\`sh
terraform destroy
\`\`\`

Confirm the ALB, Auto Scaling group, instances, NAT Gateways, Elastic IPs, and VPC resources are removed. NAT Gateways and public IPv4 addresses can continue to incur charges until deleted.

## Evidence to record

After you personally deploy it, add sanitized screenshots of the VPC/subnet map, target group healthy targets in both AZs, Auto Scaling group, and successful \`/health\` response. Never include account IDs, public IPs, credentials, or private keys. Repository code is not evidence that a deployment has been run.
