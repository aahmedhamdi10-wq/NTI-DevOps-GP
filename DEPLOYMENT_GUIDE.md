# Deployment Guide - NTI DevOps Graduation Project (Tasks 1, 2 & 3)

- **Repository:** https://github.com/aahmedhamdi10-wq/NTI-DevOps-GP
- **AWS Region:** eu-north-1 (Europe - Stockholm)
- **Git Tags:** task-1, task-2, task-3

---

## Part 1 - Task 1: Local Containerized Stack (Docker & CI)

### 1.1 Architecture & Container Setup
- **Web Application (app):** Python 3.12 Flask app served by Gunicorn (`gunicorn --bind 0.0.0.0:3000 --workers 2 --threads 2 app:app`) on port 3000, running as non-root user `appuser` inside a slim container image.
- **Database (db):** PostgreSQL 16 (Alpine) backed by a named Docker volume (`pgdata`) so data survives container restarts.
- **Orchestration:** `docker-compose.yml` manages internal bridge networking, `.env` injection, and startup health checks.

### 1.2 Run Locally with One Command
    git clone https://github.com/aahmedhamdi10-wq/NTI-DevOps-GP.git
    cd NTI-DevOps-GP
    cp .env.example .env   # Configure DB_HOST=db, DB_USER, DB_PASSWORD, DB_NAME
    docker compose up -d --build

### 1.3 Local Verification & CI
- Check container status: `docker compose ps`
- Process liveness check: `curl -i http://localhost:3000/healthz` (200 OK)
- Database connectivity check: `curl -i http://localhost:3000/db-check` (200 OK; returns 500 when DB stops and recovers to 200 automatically once DB restarts without restarting the app).
- **CI Pipeline:** `.github/workflows/ci.yml` lints Python (`flake8`), validates Ansible playbooks (`--syntax-check`), and verifies Docker image builds on every push.

---

## Part 2 - Task 2: AWS Infrastructure (AWS Management Console)

### 2.1 Architecture Diagram
    [ Internet Users ]
           |
     HTTP :80 (301 Redirect) / HTTPS :443
           v
    +-------------------------------------------------+
    | Application Load Balancer (ahmed-hamdi-nti-alb) |
    | Public Subnets (eu-north-1a & eu-north-1b)      |
    +-------------------------------------------------+
           |
     HTTPS :443 (End-to-End TLS)
           v
    +-------------------------------------------------+
    | Auto Scaling Group (ahmed-hamdi-nti-asg)        |
    | Private Subnets (eu-north-1a & eu-north-1b)     |
    | [ EC2: NGINX :443 -> Gunicorn 127.0.0.1:3000 ]  |
    +-------------------------------------------------+
           |                         |
     IAM Role (GetSecretValue)  TCP :5432 (SG Restricted)
           v                         v
    +-----------------------+   +-----------------------------+
    | AWS Secrets Manager   |   | Amazon RDS (PostgreSQL)     |
    | Ahmed-Hamdi-NTI-DB-   |   | ahmed-hamdi-nti-rds         |
    |       Secret          |   | Private Subnets (Isolated)  |
    +-----------------------+   +-----------------------------+

### 2.2 AWS Resources Inventory
| Resource Type | Name / Identifier | Configuration & Purpose |
| :--- | :--- | :--- |
| VPC | `ahmed-hamdi-nti-vpc` | Custom VPC (`10.0.0.0/16`) isolating public edge from private compute/DB tiers |
| Subnets | Public & Private Subnets | Deployed across `eu-north-1a` and `eu-north-1b` for Multi-AZ high availability |
| Internet & NAT Gateways | `ahmed-hamdi-nti-igw` / NAT | Public routing for ALB; controlled outbound internet access for private EC2 instances |
| Security Groups | `alb-sg`, `app-sg`, `rds-sg` | `alb-sg` allows 80/443 from internet; `app-sg` allows 80/443 only from `alb-sg`; `rds-sg` allows 5432 only from `app-sg` |
| Application Load Balancer | `ahmed-hamdi-nti-alb` | Internet-facing ALB; redirects HTTP:80 to HTTPS:443 (301) and terminates TLS on 443 |
| Target Group | `ahmed-hamdi-nti-tg` | Forwards encrypted HTTPS traffic (443) to ASG instances; health check on `/healthz` |
| Launch Template | `ahmed-hamdi-nti-lt` | Ubuntu AMI, `t3.micro`, IAM Instance Profile, User Data running `ansible-pull` on boot |
| Auto Scaling Group | `ahmed-hamdi-nti-asg` | Min 2, Desired 2, Max 3 across 2 AZs with ELB health checks & self-healing |
| Database | `ahmed-hamdi-nti-rds` | Managed PostgreSQL RDS in private subnets (`PubliclyAccessible: False`), automated backups & snapshot `ahmed-hamdi-nti-rds-backup` |
| Secrets Manager | `Ahmed-Hamdi-NTI-DB-Secret` | Stores `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME` encrypted at rest |
| IAM Role & Profile | `ahmed-hamdi-nti-ec2-role` | Least-privilege access (`secretsmanager:GetSecretValue` on DB secret + `AmazonSSMManagedInstanceCore`) |
| Container Registry | `nti-flask-app` (ECR) | Private container registry for application images |

### 2.3 Console Provisioning Summary
1. **Networking:** Created VPC (`10.0.0.0/16`), 2 Public Subnets and 2 Private Subnets across `eu-north-1a` and `eu-north-1b`, Internet Gateway, NAT Gateway, and Route Tables.
2. **Security Groups:** Configured strict tier isolation (`Internet -> alb-sg -> app-sg -> rds-sg`) with zero public SSH ports open.
3. **Secrets & IAM:** Created `Ahmed-Hamdi-NTI-DB-Secret` in Secrets Manager and attached a least-privilege IAM Role + SSM permissions to EC2.
4. **Database:** Provisioned PostgreSQL RDS (`ahmed-hamdi-nti-rds`) in private subnets with automated backups enabled.
5. **Load Balancing & Auto Scaling:** Created Target Group (`HTTPS:443`, `/healthz`), ALB (`HTTP:80 -> HTTPS:443` redirect), Launch Template with `ansible-pull` User Data, and ASG across 2 AZs.

---

## Part 3 - Task 3: Configuration Management & Zero-Downtime Operations (Ansible)

### 3.1 Ansible Project Structure (`ansible/`)
- `ansible/local.yml`: Master playbook executed locally via `ansible-pull` on boot and on demand.
- `ansible/deploy.yml`: Targeted deployment playbook for rolling application updates.
- `ansible/group_vars/all.yml`: Environment and application configuration variables (no plaintext secrets).
- **Roles:**
  - `hardening` (`tags: [hardening, security]`): Applies security updates, enables `unattended-upgrades`, configures `chrony` time sync, enforces `UFW` (`default deny incoming`, allows 22, 80, 443), and locks down SSH (`PermitRootLogin no`, `PasswordAuthentication no`).
  - `docker` (`tags: [docker]`): Installs Docker and `boto3`, configures JSON log rotation (`max-size: 10m`, `max-file: 3`) in `/etc/docker/daemon.json`.
  - `nginx` (`tags: [nginx, tls]`): Generates self-signed TLS certificate (`0600` key permissions, idempotent `creates:` guard), configures NGINX reverse proxy with TLS 1.2/1.3, HSTS, security headers (`X-Frame-Options`, `X-Content-Type-Options`, `Referrer-Policy`), rate limiting, gzip compression, and `/etc/logrotate.d/nginx`.
  - `app` (`tags: [app, deploy]`): Clones/updates repository, fetches RDS credentials at runtime from AWS Secrets Manager (`no_log: true`), renders `.env` (`0600`), builds Docker image, and runs `nti-flask` bound to `127.0.0.1:3000` with `--restart unless-stopped`, `--memory=256m`, `--cpus=0.5`, and container `HEALTHCHECK`.

### 3.2 How New ASG Instances Self-Configure
When the Auto Scaling Group launches a replacement or scale-out instance, EC2 User Data installs `ansible` and executes:

    ansible-pull -U https://github.com/aahmedhamdi10-wq/NTI-DevOps-GP.git -C main -i localhost, ansible/local.yml

This automatically hardens the OS, generates its TLS certificate, configures NGINX, retrieves DB credentials from Secrets Manager, starts the Flask container, and passes ALB health checks with zero manual intervention.

### 3.3 Zero-Downtime Deployment & Selective Tags
- **Zero-Downtime Rolling Release:** Push code changes to `main` and trigger an ASG Instance Refresh (`MinHealthyPercentage=50%`, `MaxHealthyPercentage=100%`). New instances bootstrap with the updated code and pass ALB `/healthz` checks before old instances are drained and terminated.
- **Selective Role Execution:**

      sudo ansible-playbook /opt/nti-app/ansible/local.yml --tags nginx
      sudo ansible-playbook /opt/nti-app/ansible/local.yml --tags app

- **Dry-Run Verification:**

      sudo ansible-playbook /opt/nti-app/ansible/local.yml --check --diff

---

## Part 4 - Verification Evidence

### Task 1 & Task 2 Screenshots (`screenshots/`)
- `screenshots/task2/01.png` - `screenshots/task2/14.png`: Local Docker Compose stack, `/healthz` & `/db-check` tests, VPC, Subnets, Security Groups, RDS, Secrets Manager, ALB, Target Group health, and ASG Multi-AZ self-healing proof.

### Task 3 Screenshots (`screenshots/task3/`)
- `screenshots/task3/01.png` - `03.png`: End-to-end HTTPS architecture, ALB listeners (`80 -> 443` redirect & `443` TLS forwarding), and target group health.
- `screenshots/task3/05.png`: Zero-downtime deployment continuous `curl` test (`HTTP=200` with zero failed requests during `v1.0 -> v2.0` rollout).
- `screenshots/task3/06.png`: Live application served over HTTPS reading and writing persistent records in PostgreSQL RDS (`project_notes`).
- `screenshots/task3/07.png`: Ansible idempotency (`ok=10 changed=0 failed=0`), `UFW` active firewall rules, SSH hardening (`PermitRootLogin no`, `PasswordAuthentication no`), and healthy `nti-flask` container bound to `127.0.0.1:3000`.
- `screenshots/task3/08.png`: Instance TLS certificate & cipher scan (`TLSv1.2` / `TLSv1.3`, `least strength: A`), `ansible-playbook --check --diff` (`changed=0`), and RDS backup snapshot (`ahmed-hamdi-nti-rds-backup`).
- `screenshots/task3/09.png`: Final AWS Console teardown proof confirming all billable resources were cleanly deleted.

---

## Part 5 - Teardown Procedure
To destroy all AWS resources cleanly and prevent ongoing charges:
1. **Auto Scaling Group:** Delete `ahmed-hamdi-nti-asg` (terminates all EC2 instances).
2. **Load Balancing:** Delete `ahmed-hamdi-nti-alb`, then delete Target Group `ahmed-hamdi-nti-tg`.
3. **Database:** Delete RDS instance `ahmed-hamdi-nti-rds` (skip final snapshot when tearing down) and delete manual snapshots if no longer needed.
4. **Compute & Secrets:** Delete Launch Template `ahmed-hamdi-nti-lt`, Secrets Manager secret `Ahmed-Hamdi-NTI-DB-Secret`, and ECR images.
5. **Networking:** Release Elastic IPs, delete NAT Gateway, Internet Gateway, Subnets, Security Groups, and `ahmed-hamdi-nti-vpc`.
