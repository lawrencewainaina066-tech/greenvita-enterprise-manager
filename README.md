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

Working development workflows include biomass harvest recording, inventory item registration, production batch creation, laboratory result recording, dashboard totals, and the GV-001 experimental feedstock calculation. The AI screen connects to a server-side OpenAI Responses API adapter when configured; the API key is never sent to the browser. The model receives a limited read-only enterprise snapshot and cannot mutate operational records.

Sales & Distribution, Finance, Reports and Research & Crop Trials remain roadmap placeholders. Authentication now includes password login, expiring bearer tokens, administrator/operator roles, administrator-managed operator accounts and audit events for supported actions. The frontend validates an existing session against the API. These controls are an initial implementation, not a completed security certification; inventory lot traceability, tested backups, monitoring, rate limiting, and independent security review remain outstanding. Alembic migrations are explicit and must be reviewed against a backup before applying them to any database containing existing records. The API intentionally refuses to start with `ENVIRONMENT=production` until production controls are reviewed and approved.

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

Batch status changes use `PATCH /api/v1/batches/{batch_code}/status`. Every transition is recorded in batch history. Operational endpoints require a valid active user bearer token. User and audit-management endpoints additionally require the administrator role. The application remains development-stage; do not use it as the sole system of record for commercial stock control until backups, monitoring, access review and independent security testing are in place.

Backend tests cover request validation, inventory balances, batch transitions, laboratory-result linkage, database health and clean-database migration.
