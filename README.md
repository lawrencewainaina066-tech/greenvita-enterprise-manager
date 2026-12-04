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

GREENVITA supports a local Ollama provider and an optional OpenAI provider. The model receives the user's question plus a limited read-only summary of recorded harvest totals, inventory levels and recent production batches. It cannot call tools or change database records.

### Local Ollama (recommended for no API subscription)
1. Install Ollama for Windows and download a model, for example `ollama run qwen2.5:3b`.
2. In Windows PowerShell, allow Ollama to accept connections from Docker Desktop:
   ```powershell
   [Environment]::SetEnvironmentVariable("OLLAMA_HOST", "0.0.0.0:11434", "User")
   ```
   Quit Ollama from the system tray and reopen it. Allow Windows Firewall access only on a private network. Do not expose port 11434 to the public internet.
3. In the repository root, open `.env` and set `AI_PROVIDER=ollama`, `OLLAMA_BASE_URL=http://host.docker.internal:11434`, and `OLLAMA_MODEL=qwen2.5:3b`. Leave `OPENAI_API_KEY` blank.
4. Restart the API with `docker compose up -d --force-recreate api`.
5. Test the assistant from the GREENVITA web app or the `/api/v1/ai/ask` endpoint.

Docker uses `host.docker.internal` to reach Ollama running on the Windows host. If the API cannot connect, confirm Ollama was restarted after setting `OLLAMA_HOST`.

### Optional OpenAI API
Set `AI_PROVIDER=openai`, add a valid `OPENAI_API_KEY`, and set `AI_MODEL`. API usage is billed separately from a ChatGPT subscription. Never paste an API key into chat, screenshots, source code, GitHub commits, or the browser frontend. If a key is exposed, revoke it and create a new one.

## Current scope and limitations

Working development workflows include biomass harvest recording, inventory receipts/issues/adjustments, production batch tracking, laboratory result recording, the GV-001 experimental biomass calculation, customer registration, sales orders and dispatch references, a manually maintained income/expense ledger, crop-trial plans and dated observations, organisation profile settings, and consolidated reports with CSV export. Sales, finance, research and administration workflows are presentation-stage development features backed by the local database and API. The public static frontend also has a browser-local simulator with synthetic records; its data is stored in each visitor's browser and is not shared with the presenter. The Windows presentation launcher seeds the local database only when it is empty and skips seeding if existing records are found.

Important limitations: the finance ledger is not double-entry accounting, bank-reconciled or audited; sales order totals are a pipeline value rather than proof of payment; crop-trial observations do not establish efficacy; and the administration screen edits a workspace profile only. User authentication, enforced role-based permissions, invitations, tamper-resistant audit controls, inventory lot traceability, backups, monitoring and a security review are not yet implemented. All API write endpoints are development-only and must not be exposed publicly or used for real commercial operations. Alembic runs explicit schema revisions at API startup. The API intentionally refuses to start with `ENVIRONMENT=production` until required security controls are completed.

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
- Customer and sales order workflows, with confirmation and dispatch-reference tracking.
- Manual income/expense ledger and finance summary endpoints.
- Crop-trial registration and observation logging.
- Organisation profile settings and proposed role descriptions (not enforced permissions).
- Consolidated management report endpoint with CSV export from the frontend.

Inventory movement examples:
- `POST /api/v1/inventory/{item_id}/movements` with `movement_type=receipt` or `issue` and a positive quantity.
- `movement_type=adjustment` sets the counted on-hand balance to the supplied quantity.
- An issue that would make stock negative is rejected.

Batch status changes use `PATCH /api/v1/batches/{batch_code}/status`. Every transition is recorded in batch history. These endpoints are currently development-only and are not protected by user authentication; do not expose this API publicly or use it for real commercial stock control yet.

Backend tests cover request validation, inventory balances, batch transitions, laboratory-result linkage, database health and clean-database migration.
