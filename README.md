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

### First administrator account

Before the first sign-in, set `BOOTSTRAP_ADMIN_EMAIL`, `BOOTSTRAP_ADMIN_NAME`, and a unique one-time `BOOTSTRAP_ADMIN_TOKEN` in the repository-root `.env` file. Generate a token locally, for example:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Keep the token private. Restart the API with `docker compose up -d --force-recreate api`, open the web application, and use the configured email, token, and a password of at least 12 characters to create the first administrator. The bootstrap endpoint closes permanently after the first account is created; the token is not stored by the frontend.

## Free public demo deployment

The repository includes a Render Blueprint in `render.yaml` for a single-origin public demo and an external Neon PostgreSQL database. This avoids a paid server plan, but it is **not a production deployment**:

- Render's free web service spins down after 15 minutes without traffic; waking it can take about a minute. It has an ephemeral filesystem and free usage quotas.
- Neon's free database is limited to 1 GB per project and 100 compute-unit hours per month, scales to zero after inactivity, and does not include production-grade backup or uptime guarantees.
- Do not use the free demo for confidential or business-critical records. Keep separate exports of any demonstration data.
- The service runs with `ENVIRONMENT=demo`. The API intentionally refuses `ENVIRONMENT=production` until production controls and an independent review are completed.

To deploy:

1. Create a free Neon project and database. In Neon, copy the pooled connection string and keep it private. SQLAlchemy accepts Neon's standard `postgresql://` URL; the application selects the installed Psycopg 3 driver automatically.
2. Push this repository, including `render.yaml`, to a GitHub branch you control.
3. In Render, choose **New → Blueprint**, connect the repository and select the branch. Render reads `render.yaml`, creates a free Docker web service, and prompts for `DATABASE_URL`, `BOOTSTRAP_ADMIN_EMAIL`, and `BOOTSTRAP_ADMIN_NAME`. Use the Neon connection string and your chosen first-admin identity. Render generates the JWT and one-time bootstrap secrets.
4. After the deploy is healthy, open the Render service URL. Get the generated `BOOTSTRAP_ADMIN_TOKEN` from that service's environment settings and use it once on the first-run screen. The first-admin token and database URL must not be committed or shared in chat.
5. Test login and the health endpoint. Check Neon and Render usage limits periodically; free-tier terms and quotas can change.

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

Working development workflows include biomass harvest recording, inventory item registration and movements, production batch status and history, laboratory result recording, dashboard totals, research trials and observations, customer and sales-order tracking, cashbook entries, reports, and the GV-001 experimental feedstock calculation. The AI screen connects to a server-side provider when configured; the API key is never sent to the browser. The model receives a limited read-only enterprise snapshot and cannot mutate operational records.

Authentication includes password login, expiring bearer tokens, administrator/operator roles, administrator-managed operator accounts, first-run administrator bootstrap, and audit events for supported actions. The frontend validates sessions against the API. These controls are an initial implementation, not a completed security certification; inventory lot traceability, tested backups, monitoring, rate limiting, and independent security review remain outstanding. Alembic migrations are explicit and must be reviewed against a backup before applying them to any database containing existing records. The API intentionally refuses to start with `ENVIRONMENT=production` until production controls are reviewed and approved.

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
