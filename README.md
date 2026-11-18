# GREENVITA Enterprise Manager

GREENVITA Enterprise Manager is a development-stage operations system for a small organic-inputs research and manufacturing pilot. It includes a React + TypeScript web interface, FastAPI API, PostgreSQL database, experimental GV-001 biomass calculation, and an early Tauri desktop shell.

## Windows setup

Requirements:
- Git for Windows
- Node.js (LTS) and npm
- Docker Desktop with the Linux container engine running
- PowerShell

From the repository root in PowerShell:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\scripts\setup-windows.ps1
```

When setup completes, start the web interface:

```powershell
.\scripts\run-windows.ps1
```

Open:
- Web application: http://localhost:5173
- API documentation: http://localhost:8000/docs
- API health check: http://localhost:8000/api/v1/health

If PowerShell cannot find Node or npm in the current session, run:

```powershell
$env:Path += ";C:\Program Files\nodejs"
```

To stop the backend containers:

```powershell
docker compose down
```

To stop containers and delete the local PostgreSQL data volume (this permanently deletes local records):

```powershell
docker compose down -v
```

## Automated checks

GitHub Actions runs:
- Frontend TypeScript check and production build
- Backend request-validation tests

Run backend tests locally from the repository root:

```powershell
docker compose exec api pytest -q
```

Run the frontend build from `apps/web`:

```powershell
npm run build
```

## GREENVITA AI configuration

The AI assistant uses the official OpenAI Python SDK and the Responses API from the backend. It sends the user's question plus a limited read-only summary of recorded harvest totals, inventory levels and recent production batches. The model cannot call tools or change database records. The OpenAI key is held only by the backend and must never be placed in frontend code or committed to Git.

1. Create an API key in the [OpenAI API platform](https://platform.openai.com/settings/organization/api-keys). API usage is billed separately from a ChatGPT subscription.
2. In the repository root, copy the example environment file:
   ```powershell
   Copy-Item .env.example .env
   notepad .env
   ```
3. Replace the placeholder value for `OPENAI_API_KEY` with your key. Keep `AI_PROVIDER=openai` and `AI_MODEL=gpt-5.5`.
4. Save the file and restart/rebuild the backend:
   ```powershell
   docker compose up --build -d
   ```
5. Open the GREENVITA AI page and send a test question.

Never paste your API key into chat, screenshots, source code, GitHub commits, or the browser frontend. If a key is accidentally exposed, revoke it and create a new one. A successful integration still depends on the API project having an active billing setup, quota and access to the configured model.

## Current scope and limitations

Working development workflows include biomass harvest recording, inventory item registration, production batch creation, laboratory result recording, dashboard totals, and the GV-001 experimental feedstock calculation. The AI screen connects to a server-side OpenAI Responses API adapter when configured; the API key is never sent to the browser. The model receives a limited read-only enterprise snapshot and cannot mutate operational records.

Sales & Distribution, Finance, Reports, Administration and Research & Crop Trials are roadmap placeholders, not completed workflows. Authentication, role-based permissions, tamper-resistant audit controls, inventory lot traceability, backups, monitoring and a security review are not yet implemented. Alembic now runs a baseline schema migration automatically at API container startup; future schema changes must be added as explicit migration revisions. The API intentionally refuses to start with `ENVIRONMENT=production` until these controls are completed.

## Scientific and regulatory note

GV-001, SOILREVIVE, BIOGROW GRANULES and VIGORMAX are experimental or pilot concepts. Calculated biomass quantities do not establish nutrient grade, efficacy, safety, shelf life or regulatory compliance. Use accredited laboratory testing, controlled field trials and the applicable Kenyan regulatory review before product claims or commercial release.

This software is an operational development starter, not a validated manufacturing control system or certified ERP.


## Backend workflow API

The development API includes:
- `GET /api/v1/health` — checks API and database connectivity.
- Biomass harvest creation and listing, with dry-matter percentage calculated from measured weights.
- Inventory item registration, opening-balance recording, receipts, issues, absolute stock adjustments, and movement history.
- Production batch creation and status history.
- Controlled batch progression: planned → in production → awaiting QC → released/rejected. A laboratory result must exist before release consideration; this is not an automated quality pass.
- Laboratory result recording and retrieval by batch.
- GV-001 experimental biomass calculation and an AI provider status boundary.

Inventory movement examples:
- `POST /api/v1/inventory/{item_id}/movements` with `movement_type=receipt` or `issue` and a positive quantity.
- `movement_type=adjustment` sets the counted on-hand balance to the supplied quantity.
- An issue that would make stock negative is rejected.

Batch status changes use `PATCH /api/v1/batches/{batch_code}/status`. Every transition is recorded in batch history. These endpoints are currently development-only and are not protected by user authentication; do not expose this API publicly or use it for real commercial stock control yet.

Backend tests cover request validation, inventory balances, batch transitions, laboratory-result linkage, database health and clean-database migration.
