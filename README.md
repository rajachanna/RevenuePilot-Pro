<div align="center">

# RevenuePilot Pro
### Consent-aware sales pipeline and lead-qualification automation

**Explainable Lead Scoring · CRM Pipeline · Reviewable Outreach · Follow-up Tasks · Signed Webhooks**

[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](#getting-started)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115%2B-009688?logo=fastapi&logoColor=white)](#architecture)
[![CI](https://github.com/rajachanna/RevenuePilot-Pro/actions/workflows/ci.yml/badge.svg)](https://github.com/rajachanna/RevenuePilot-Pro/actions/workflows/ci.yml)
[![MIT](https://img.shields.io/badge/License-MIT-4b5563)](LICENSE)
[![Status](https://img.shields.io/badge/Status-LOCAL%20PROTOTYPE-16a34a)](#implementation-status)

[**Dashboard source**](src/revenuepilot/static/index.html) · [**Offline demo**](scripts/demo.py) · [**Case study**](docs/CASE_STUDY.md) · [**Client brief**](docs/CLIENT_BRIEF.md) · [**Security**](SECURITY.md)

</div>

---

## A sales workflow clients can actually inspect

Service businesses receive sales inquiries from websites, referrals and marketplaces, but prioritization and follow-up are hard to coordinate. RevenuePilot Pro implements **local** lead intake, transparent lead scores, explicit sales-pipeline stages, operator-reviewed outreach drafts and due-task management. The product is a portfolio prototype that runs fully **offline** with sample data and no vendor account.

**What it does not claim:** A trained conversion-prediction AI, Gmail/HubSpot/n8n integration, outbound messages, real revenue, production deployment, customer conversion uplift, or automatic leads. Optional external connectors are future work.

## Working features

| Module | Implemented | Business purpose |
|---|---|---|
| Lead capture | Strict API, email normalization, atomic duplicate blocking | Clean pipeline |
| Explainable priority | Deterministic scoring + detailed reasons; no-permission cap | Reviewable triage, *not* calibrated AI |
| Source import | Safe CSV import (200 KB / 250 rows) and formula-safe export | Move approved data from spreadsheets |
| Pipeline | New → Qualified → Contacted → Meeting → Won/Lost with guarded transitions | Traceable progress |
| Outreach drafts | Three local templates + manual approve/reject (no send) | Human-controlled messaging |
| Task board | Manual due tasks and completion | Avoid lost follow-ups |
| Form webhook | Optional HMAC-SHA256 timestamp signature, event idempotency | Signed inbound lead capture |
| Dashboard | Local responsive CRM workspace with basic metrics | Client-visible proof of functionality |
| Audit log | Timestamped metadata about state changes | Traceability without exposing contact text |
| Tests | Offline pytest suite, synthetic demo, GitHub Actions | Repeatable behavior checks |

## Preview

![RevenuePilot Pro local dashboard](docs/dashboard-preview.webp)

*Static dashboard presentation with synthetic example records. No real client records or hosted backend are shown.*

## Architecture

```mermaid
flowchart LR
    A[Operator / CSV] --> B[FastAPI validated intake]
    W[Signed website form] --> H[HMAC verification] --> B
    B --> C[(Local SQLite)]
    C --> D[Explainable score & source reasons]
    C --> E[Sales pipeline / follow-up tasks]
    C --> F[Consent gated outreach draft]
    F --> G{Manual approval?}
    G --> I[Stored decision: NOT SENT]
    C --> J[Operator dashboard]
```

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for privacy boundaries.

## Getting started

Requires Python 3.11+. Clone and install:

```bash
git clone https://github.com/rajachanna/RevenuePilot-Pro.git
cd RevenuePilot-Pro
python -m venv .venv
# macOS/Linux: source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -e ".[dev]"
cp .env.example .env
```

Replace the `RP_OPERATOR_KEY` placeholder with a **random 40-character secret** and load environment variables. `.env` is **not automatically loaded** by Uvicorn when running outside Docker.

```bash
# macOS / Linux
set -a; source .env; set +a
uvicorn revenuepilot.api:app --host 127.0.0.1 --port 8000
```

- Dashboard: **http://127.0.0.1:8000/**
- API docs: **http://127.0.0.1:8000/docs**
- Health: **http://127.0.0.1:8000/health**

To call private APIs supply `X-Operator-Key`:

```bash
curl -H "X-Operator-Key: YOUR_OPERATOR_SECRET" http://127.0.0.1:8000/api/metrics
```

On Windows PowerShell, set `RP_OPERATOR_KEY` and `RP_DB_PATH` using `$env:RP_OPERATOR_KEY = '...'` before running Uvicorn.

### Docker

```bash
# edit .env with a secure key first
docker compose up --build
```

The example `compose.yaml` binds the service to `127.0.0.1:8000` and uses a named SQLite volume.

## Reproducible client demo

```bash
python scripts/demo.py
python -m pytest -q
```

The demo creates an isolated temporary database; it adds a **fictional** lead, demonstrates duplicate rejection, moves pipeline stage, creates and approves a draft without sending, schedules a task, checks metadata-only audit and prints a score summary. No personal data, external credentials or vendor accounts are involved.

See [current GitHub Actions results](https://github.com/rajachanna/RevenuePilot-Pro/actions/workflows/ci.yml) for verifiable CI output.

### CSV template

Try [examples/sample_leads.csv](examples/sample_leads.csv). The import does **not** automatically assume contact permission. Duplicate emails are blocked; invalid records are counted instead of silently accepted.

### Signed inbound lead form

The optional `/webhook/lead` is **disabled** until `RP_WEBHOOK_SECRET` (32+ random characters) is configured. For every request, add headers:

- `X-RP-Timestamp`: Unix seconds
- `X-RP-Event-ID`: unique random event identifier (8–100 alphanumeric / underscore / dash characters)
- `X-RP-Signature`: hex HMAC-SHA256 of `timestamp + '.' + exact_raw_json_bytes` using `RP_WEBHOOK_SECRET`

Repeated event IDs will not create extra leads. The source is forced to `inbound_form` by the server. Use TLS, rate limits, consent notices and operator-only access for any real deployment. See [SECURITY.md](SECURITY.md).

## Implementation status

| Capability | Status |
|---|---|
| Local scoring, imports, pipeline, tasks, drafts, audit | **Implemented** |
| Inbound HMAC webhook, local contract tests | **Implemented; not externally deployed** |
| Gmail sending and scheduled outbound messages | **Not implemented** |
| HubSpot/Salesforce/Zoho/Pipedrive integration | **Not implemented** |
| n8n/Make or website plugin integration | **Not implemented** |
| LLM-personalized outreach or calibrated ML lead scoring | **Not implemented** |
| Real conversion/revenue measurement | **Not available** |

## Why this matters for clients

This repository demonstrates careful backend architecture, defensible workflow decisions, secure webhook validation, explicit human review and automated test coverage. For an actual customer, integrations must be scoped and **independently tested** with approved sandbox credentials, audited contact consent, role-based access, and proper monitoring.

[Read the case study](docs/CASE_STUDY.md) · [Client scope checklist](docs/CLIENT_BRIEF.md) · [Roadmap](ROADMAP.md)

---

**Built by [Raja Channa](https://github.com/rajachanna) · [NextGen Tech Solutions](https://nextgentechdev.com)**  
Python automation · AI agent engineering · CRM workflows · Business API integrations.

*MIT-licensed educational engineering prototype. It neither sends unsolicited email nor guarantees sales results.*

---

### Contact & Collaboration

**Telegram:** [@Mukhtiarali_99](https://t.me/Mukhtiarali_99)
