# Architecture & Design Decisions - NTI DevOps Graduation Project

This document explains the engineering decisions, trade-offs, and alternatives considered across all three tasks.

---

## 1. Application & Containerization (Task 1)

### Gunicorn Worker Configuration
- **Choice:** Run Gunicorn with `--workers 2 --threads 2` on port 3000.
- **Why:** The Flask app is primarily I/O-bound (waiting on PostgreSQL queries via `psycopg_pool`). Following the `(2 x CPU) + 1` guideline sized for `t3.micro` (2 vCPUs) and a 256MB container memory limit, 2 worker processes with 2 threads each handle concurrent requests cleanly without risking OOM kills.
- **Alternative Considered:** Flask built-in development server (single-threaded, insecure, not production-grade) or 5+ Gunicorn workers (excessive RAM usage on small instances).

### Health Check Endpoint Strategy (`/healthz` vs `/db-check`)
- **Choice:**
  - **ALB Target Group & Docker HEALTHCHECK:** Use `GET /healthz` (process liveness).
  - **Monitoring & Alerting:** Use `GET /db-check` (database reachability).
- **Why:** If PostgreSQL experiences a brief failover or network hiccup, `/db-check` returns 500. If the ALB or ASG used `/db-check`, it would mark every healthy EC2 instance unhealthy simultaneously and trigger a destructive termination storm while the app processes themselves are healthy. Using `/healthz` for routing/replacement keeps the fleet stable while `/db-check` alerts operators to database issues.

### Container Image Best Practices
- **Choice:** `python:3.12-slim` base image, layered `requirements.txt` installation before copying source code, `.dockerignore` excluding `.env` and `.git`, and executing as non-root `appuser`.
- **Why:** Minimizes image size and CVE attack surface, accelerates rebuilds via Docker layer caching, and prevents privilege escalation inside the container.

---

## 2. AWS Infrastructure & Security (Task 2)

### Database Hosting: Managed Amazon RDS vs. Self-Managed PostgreSQL on EC2
- **Choice:** Managed Amazon RDS for PostgreSQL deployed in private subnets.
- **Why:** Provides automated backups, point-in-time recovery, storage persistence independent of EC2 instance lifecycles, and managed patching without operational overhead.
- **Alternative Considered:** Running PostgreSQL in Docker on EC2 (cheaper, but risks data loss on ASG instance termination and requires manual backup/failover scripting).

### Network Layout & Least Privilege Access
- **Choice:** Custom VPC across two Availability Zones (`eu-north-1a`, `eu-north-1b`) with public subnets strictly for the ALB and private subnets for EC2 instances and RDS. Administrative shell access uses AWS Systems Manager (SSM) Session Manager rather than a public bastion host or open SSH port 22.
- **Why:** Eliminates direct internet exposure for both application servers and the database (`PubliclyAccessible: False`), while SSM provides IAM-authenticated, audited shell access without managing bastion hosts or opening inbound firewall ports.

### Secrets Management
- **Choice:** AWS Secrets Manager (`Ahmed-Hamdi-NTI-DB-Secret`) accessed via an IAM Instance Profile (`secretsmanager:GetSecretValue`) and masked in Ansible with `no_log: true`.
- **Why:** Keeps credentials completely out of Git, Docker images, AMIs, and console logs, and allows credential rotation without rebuilding images.
- **Alternative Considered:** Hardcoding secrets in `.env` in Git (insecure) or EC2 User Data (visible in instance metadata/console).

---

## 3. Configuration Management & Operations (Task 3)

### Auto Scaling Configuration: Pull-Based `ansible-pull` vs. Push-Based Ansible
- **Choice:** Pull-based `ansible-pull` triggered automatically via EC2 Launch Template User Data on boot.
- **Why:** Instances in an Auto Scaling Group are ephemeral and have dynamic private IPs. With `ansible-pull`, every newly launched instance self-configures identically from Git (`main` branch) - including generating its TLS certificate and pulling secrets - without requiring a central controller to discover new IPs or connect inbound over SSH.

### End-to-End TLS & Modern Cipher Policy
- **Choice:** Terminate client HTTPS on the ALB (443) with an automatic `HTTP:80 -> HTTPS:443` 301 redirect, and re-encrypt traffic from the ALB to NGINX (443) inside each EC2 instance using TLS 1.2/1.3 only, modern AEAD ciphers, and `Strict-Transport-Security` (HSTS).
- **Why:** Ensures traffic is encrypted both over the public internet and across the internal VPC network, while NGINX proxies locally to Gunicorn on `127.0.0.1:3000`.

### Zero-Downtime Deployments
- **Choice:** ASG Instance Refresh (`MinHealthyPercentage=50%`, `MaxHealthyPercentage=100%`) gated by ALB `/healthz` health checks, combined with Ansible `--tags app` for fast in-place updates.
- **Why:** Ensures at least half the fleet serves traffic continuously while replacement instances boot, self-configure, and pass health checks - resulting in zero dropped requests during releases.

### Host Hardening, Log Rotation & Backups
- **Choice:** Defense-in-depth combining AWS Security Groups with host-level `UFW` (`default deny incoming`), SSH hardening (`PermitRootLogin no`, `PasswordAuthentication no`), `unattended-upgrades`, `chrony`, Docker/NGINX log rotation, and RDS automated backups + off-instance snapshots.
- **Why:** Protects against lateral movement inside the VPC, prevents disk exhaustion from container/web logs, and guarantees recoverability from database corruption or accidental deletion.
