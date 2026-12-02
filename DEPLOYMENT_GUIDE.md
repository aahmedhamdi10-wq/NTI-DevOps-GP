# Deployment Guide - Task 1

## 1. Architecture Overview
- Web Application (app): Python 3.12 Flask app served by Gunicorn (2 workers, 2 threads) on port 3000, running as a non-root user (appuser).
- Database (db): PostgreSQL 16 (Alpine) with a named volume (pgdata) for data persistence across restarts.
- Orchestration: Docker Compose manages networking, .env variables, and startup health checks.

## 2. Local Setup & Running
1. Clone: git clone [https://github.com/aahmedhamdi10-wq/NTI-DevOps-GP.git](https://github.com/aahmedhamdi10-wq/NTI-DevOps-GP.git) && cd NTI-DevOps-GP
2. Create .env from .env.example (set DB_HOST=db, DB_USER, DB_PASSWORD, DB_NAME).
3. Start stack: docker compose up -d --build

## 3. Verification
- docker compose ps
- curl -i http://localhost:3000/healthz
- curl -i http://localhost:3000/db-check

## 4. Security & CI
- Secrets excluded via .gitignore and .dockerignore.
- Container runs as non-root user appuser.
- GitHub Actions (.github/workflows/ci.yml) runs flake8, hadolint, and builds the Docker image on every push.
