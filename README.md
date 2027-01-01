# Nexus BI

**Business Intelligence and Decision Intelligence Platform**

Nexus BI is a web-based business intelligence platform for analyzing structured business data and understanding business performance through metrics, dashboards, profitability analysis, business insights, and reports.

The current implementation uses a Python-based analytics engine and a Next.js web application. Its initial focus is reliable, explainable business analytics. Advanced LLM and multi-agent capabilities are planned for a future version and are not represented as completed functionality.

## Table of Contents

- [Features](#features)
- [Technology Stack](#technology-stack)
- [Architecture](#architecture)
- [Repository Structure](#repository-structure)
- [Requirements](#requirements)
- [Local Development Setup](#local-development-setup)
- [Docker Setup](#docker-setup)
- [Application URLs](#application-urls)
- [API Overview](#api-overview)
- [Data and Upload Limits](#data-and-upload-limits)
- [Testing](#testing)
- [Security](#security)
- [Current Scope and Roadmap](#current-scope-and-roadmap)
- [License](#license)

## Features

### Data management

- Upload CSV and Excel (`.xlsx`) datasets.
- Store and manage uploaded datasets.
- View dataset information and analysis history.
- Enforce organization-level data ownership.
- Validate uploaded data and report data-quality issues.

### Business analytics

- Revenue and sales performance metrics.
- Order count and average order value.
- Gross profit and profit margin.
- Product, category, and regional performance.
- Returns and discount analysis.
- Daily and monthly revenue trends.
- Month-over-month revenue comparison.
- Product and category profitability analysis.
- Evidence-based business insights and recommendations.

### Reports

- Retrieve saved analysis results.
- Generate business performance reports.
- Download PDF reports.

### Ask Nexus

- Submit questions about saved analysis results.
- Retrieve deterministic answers from supported metrics and analysis data.
- Handle ambiguous or unsupported questions without inventing business statistics.

Ask Nexus is not currently an LLM-powered autonomous agent.

### Authentication and access control

- User authentication with access and refresh tokens.
- Role-based access control.
- Organization-scoped dataset access.
- Configurable secure authentication cookies.
- CSRF protection for relevant authentication operations.

## Technology Stack

| Component | Technology |
|---|---|
| Backend API | Python, FastAPI |
| Data processing | Pandas, NumPy |
| Database | SQLite for development; PostgreSQL for Docker deployment |
| ORM and migrations | SQLAlchemy, Alembic |
| Authentication | JWT, Argon2id |
| Frontend | Next.js, React, TypeScript |
| Styling | Tailwind CSS |
| Charts | Recharts |
| PDF reports | ReportLab |
| Containers | Docker, Docker Compose |
| HTTPS reverse proxy | Caddy |

## Architecture

Nexus BI is organized into the following components:

- **Frontend:** Next.js application for authentication, dataset management, dashboards, analysis history, and reports.
- **Backend:** FastAPI application providing authentication, dataset, analysis, reporting, and Ask Nexus APIs.
- **Analytics engine:** Pandas and NumPy-based processing and business calculations.
- **Database:** SQLAlchemy-managed application database.
- **Migrations:** Alembic database schema migrations.
- **Storage:** Uploaded datasets and application files.
- **Reverse proxy:** Caddy provides HTTPS access in the local Docker deployment.

## Repository Structure

```text
Nexus_BI/
â”œâ”€â”€ backend/
â”‚   â”œâ”€â”€ app/
â”‚   â”‚   â”œâ”€â”€ api/
â”‚   â”‚   â”œâ”€â”€ core/
â”‚   â”‚   â”œâ”€â”€ models/
â”‚   â”‚   â”œâ”€â”€ schemas/
â”‚   â”‚   â””â”€â”€ services/
â”‚   â””â”€â”€ tests/
â”œâ”€â”€ frontend/
â”‚   â”œâ”€â”€ app/
â”‚   â”œâ”€â”€ components/
â”‚   â”œâ”€â”€ public/
â”‚   â”œâ”€â”€ Dockerfile
â”‚   â””â”€â”€ package.json
â”œâ”€â”€ migrations/
â”‚   â””â”€â”€ versions/
â”œâ”€â”€ sample_data/
â”‚   â””â”€â”€ nexus_bi_retail_test_foundation/
â”œâ”€â”€ storage/
â”œâ”€â”€ Dockerfile.backend
â”œâ”€â”€ compose.yaml
â”œâ”€â”€ Caddyfile
â”œâ”€â”€ docker.env.example
â”œâ”€â”€ requirements.txt
â”œâ”€â”€ requirements-dev.txt
â”œâ”€â”€ alembic.ini
â””â”€â”€ README.md
```

Additional configuration files, tests, and frontend assets are maintained in their respective directories.

## Requirements

### Local development

- Windows, Linux, or macOS.
- Python 3.13.
- Node.js 22 LTS.
- npm.
- Git.

### Docker

- Docker Desktop or Docker Engine.
- Docker Compose.

## Local Development Setup

Run backend commands from the project root.

### 1. Clone the repository

```powershell
git clone https://github.com/mwaseem-3594/nexus-bi.git
cd nexus-bi
```

### 2. Create and activate the Python environment

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 3. Install backend dependencies

```powershell
python -m pip install --upgrade pip
pip install -r requirements-dev.txt
```

### 4. Configure environment variables

Create `.env` from the example only if it does not already exist:

```powershell
if (-not (Test-Path .env)) {
    Copy-Item .env.example .env
}
```

Generate a strong secret locally:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Set the generated value as `NEXUS_BI_JWT_SECRET` in `.env`. Never commit or share `.env`.

### 5. Apply database migrations

```powershell
python -m alembic upgrade head
```

### 6. Start the backend

```powershell
uvicorn backend.app.main:app --reload
```

Backend URL: `http://localhost:8000`

### 7. Configure and start the frontend

Open another terminal:

```powershell
Set-Location D:\Nexus_BI\frontend
npm install
```

Create or update `frontend/.env.local`:

```env
NEXT_PUBLIC_API_URL=http://localhost:8000
```

Start the frontend:

```powershell
npm run dev
```

Frontend URL: `http://localhost:3000`

### 8. Frontend quality checks

```powershell
npm run lint
npm run build
```

## Docker Setup

The Docker Compose configuration runs the frontend, backend, PostgreSQL, migration task, and Caddy reverse proxy.

This configuration is intended for local deployment and testing, not as a complete public production deployment.

### 1. Configure Docker environment variables

Run from the project root:

```powershell
if (-not (Test-Path .env.docker)) {
    Copy-Item docker.env.example .env.docker
}
```

Review `.env.docker` locally. Use strong, unique secrets. Never commit this file.

### 2. Validate configuration

```powershell
docker compose --env-file .env.docker -f compose.yaml config --quiet
```

### 3. Build and start services

```powershell
docker compose --env-file .env.docker -f compose.yaml up --build -d
```

### 4. Check service status

```powershell
docker compose --env-file .env.docker -f compose.yaml ps
```

### 5. Inspect logs

```powershell
docker compose --env-file .env.docker -f compose.yaml logs --tail=100
```

### 6. Stop services

```powershell
docker compose --env-file .env.docker -f compose.yaml down
```

This does not request deletion of named volumes. Avoid `down -v` unless intentionally deleting persistent data.

## Application URLs

| Resource | URL |
|---|---|
| Frontend | https://localhost:8443 |
| API health | https://localhost:8443/health |
| API readiness | https://localhost:8443/ready |
| Swagger documentation | https://localhost:8443/docs |
| ReDoc documentation | https://localhost:8443/redoc |
| OpenAPI specification | https://localhost:8443/openapi.json |

Caddy uses an internal TLS certificate. A browser security warning may appear until the local certificate authority is trusted.

The proxy is bound to localhost.

## API Overview

The backend exposes versioned API routes under `/api/v1`.

| Area | Route | Purpose |
|---|---|---|
| Authentication | `/api/v1/auth` | Login, refresh, logout |
| Datasets | `/api/v1/datasets` | Dataset operations and analysis |
| Reports | `/api/v1/reports` | Reports and PDF downloads |
| Ask Nexus | `/api/v1/ask-nexus` | Questions about saved analysis |

Use `/docs` to inspect available operations, request schemas, and responses.

## Data and Upload Limits

| Limit | Value |
|---|---:|
| Supported formats | CSV, XLSX |
| Maximum file size | 25 MB |
| Maximum rows | 1,000,000 |
| Maximum columns | 500 |
| Maximum cells | 5,000,000 |
| Maximum expanded XLSX size | 128 MB |

Actual processing capacity also depends on available system memory.

The included retail test dataset is synthetic. It is intended for software testing and does not represent actual market conditions.

## Testing

Run backend tests from the project root:

```powershell
python -m pytest backend/tests -q
```

Collect tests without executing them:

```powershell
python -m pytest backend/tests --collect-only -q
```

Run a specific test module:

```powershell
python -m pytest backend/tests/test_ingestion.py -q
```

Run frontend checks from the frontend directory:

```powershell
npm run lint
npm run build
```

## Security

The application includes:

- Argon2id password hashing.
- JWT-based authentication.
- Configurable token lifetimes.
- Role-based authorization.
- Organization-level data ownership checks.
- CSRF protection for relevant authentication operations.
- Configurable secure authentication cookies.
- Upload validation and resource limits.
- Environment-based secret configuration.

Before public production deployment:

1. Use a properly secured PostgreSQL database.
2. Configure HTTPS with a trusted certificate.
3. Use strong, unique application and database secrets.
4. Configure secure cookies and CORS for the deployment domain.
5. Restrict database and internal service access.
6. Configure persistent storage and tested backups.
7. Establish monitoring, logging, and recovery procedures.
8. Review dependencies and security vulnerabilities.
9. Test authentication, authorization, tenant isolation, and upload controls.

The included local Docker configuration is not a production security certification.

## Current Scope and Roadmap

### Current implementation

- CSV and Excel ingestion.
- Data validation and quality checks.
- Pandas-based business analytics.
- Revenue, profitability, returns, and growth analysis.
- Business insights and recommendations.
- Dataset and analysis history.
- Authentication and organization-level access control.
- PDF business reports.
- Deterministic Ask Nexus question handling.
- Docker-based local deployment.

### Future direction

- LLM-powered natural-language business analysis.
- AI agent orchestration.
- Advanced forecasting and predictive analytics.
- Industry-specific analytics.
- Expanded deployment and enterprise operations.

These are future development directions, not claims about currently implemented functionality.

## License

No open-source license is currently specified in this repository. All rights remain with the respective rights holder unless a license is added.
