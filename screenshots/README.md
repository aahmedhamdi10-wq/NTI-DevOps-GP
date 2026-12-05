# Verification Screenshots Index

## Tasks 1 & 2 (`screenshots/`)
- `01.png` - `14.png`: Local Docker Compose execution, `/healthz` and `/db-check` verification, VPC & Multi-AZ subnets, Security Groups isolation, RDS PostgreSQL, Secrets Manager, ALB HTTPS listener, Target Group health, and ASG self-healing instance replacement.

## Task 3 (`screenshots/task3/`)
- `01.png` - `03.png`: End-to-end HTTPS ALB & NGINX configuration and healthy targets.
- `05.png`: Zero-downtime rolling deployment continuous `curl` verification (`HTTP=200` with zero dropped requests).
- `06.png`: Live HTTPS application reading and writing persistent data to PostgreSQL RDS.
- `07.png`: Ansible idempotency (`changed=0`), UFW active firewall, SSH hardening (`PermitRootLogin no`, `PasswordAuthentication no`), and healthy `nti-flask` container on `127.0.0.1:3000`.
- `08.png`: Server TLS certificate & cipher audit (`TLSv1.2` / `TLSv1.3`, grade `A`), `ansible-playbook --check --diff`, and RDS backup snapshot (`ahmed-hamdi-nti-rds-backup`).
- `09-aws-resources-destroyed.png`: Final AWS Console teardown confirmation.
