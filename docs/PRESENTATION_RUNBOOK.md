# GREENVITA Presentation Edition

This branch is a presentation-only working copy. It is based on `main` and is isolated from production. Do not merge it into `main` merely to conduct a presentation.

## Local Windows presentation

Requirements: Git for Windows, Node.js LTS, npm, and Docker Desktop (Linux engine running).

1. Open PowerShell and clone the repository if you do not already have it:
   ```powershell
   git clone https://github.com/lawrencewainaina066-tech/greenvita-enterprise-manager.git
   cd greenvita-enterprise-manager
   git fetch origin
   git switch --track origin/presentation/demo-ready
   ```
   If the repository is already on your laptop, use `git fetch origin` followed by `git switch presentation/demo-ready` (or `git switch --track origin/presentation/demo-ready` if it is new locally).
2. Start Docker Desktop and wait until its engine is running.
3. Run:
   ```powershell
   Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
   .\scripts\prepare-presentation.ps1
   ```
4. The script starts PostgreSQL and the FastAPI API, waits for the API health check, builds the frontend, launches the Vite development server in a separate PowerShell window, and opens the browser.
5. Presentation URLs:
   - Web app: http://localhost:5173
   - API docs: http://localhost:8000/docs
   - API health: http://localhost:8000/api/v1/health

The script is non-destructive. It does not run production deployments, erase database volumes, or change the `main` branch. It uses the local `.env` file and creates it from `.env.example` only when missing. After the API becomes healthy, it runs `backend/scripts/seed_presentation.py`: synthetic sample records are inserted only if the local database contains no existing operational records. If any records already exist, the seeder skips without changing them.

## AI assistant

The project is configured for local Ollama by default. For live AI during the presentation, ensure Ollama is installed, the model in `.env` is downloaded, and the API container can reach Ollama through `host.docker.internal:11434`. Do not expose Ollama's port to the public internet. If AI is unavailable, present the AI screen as a configured integration that is temporarily offline; do not imply that an answer was generated.

## Online presentation

A Cloudflare Pages preview can be used only if the repository's Pages project is already connected and configured to build this branch. The previously recorded successful preview was for a different commit/branch; it does not prove this new branch has deployed. After pushing this branch, check the Cloudflare Pages deployment list for a preview associated with `presentation/demo-ready`. Do not point a production domain at this branch.

The online static frontend and the local API are separate. The public frontend now includes a browser-local presentation simulator with synthetic sample records; new changes are stored in that visitor's browser only and are not shared with the presenter or other visitors. Live AI is not connected in browser-only mode. The local API binds to loopback (127.0.0.1) and supports database-backed workflows on the presenter's laptop. Do not expose the development API or database to the internet.

## Suggested presentation flow

1. Dashboard — introduce the GREENVITA operations workspace.
2. Biomass Farms — demonstrate harvest recording and biomass totals.
3. Inventory — demonstrate item balances and stock movements.
4. Formulation Lab — explain the GV-001 experimental feedstock calculation.
5. Production — demonstrate a batch and its controlled status progression.
6. Quality Control — show laboratory result recording and the release/rejection decision boundary.
7. GREENVITA AI — demonstrate only if the local Ollama connection is responding.
8. Sales & Distribution — register a demo customer, create an order, confirm it, and record a dispatch reference.
9. Finance — enter a clearly labelled sample income or expense and review the ledger summary.
10. Research & Crop Trials — register a controlled trial with treatment/control groups and add a dated observation.
11. Reports — review consolidated live totals and export the summary CSV.
12. Administration — edit the demo organisation profile and explain the proposed role model. Do not present the role descriptions as active access controls.

## Data and claims

Use synthetic presentation records only. Clearly identify them as demo data and never enter real customer, supplier, employee, financial, or confidential farm information. The Finance screen is a simple manual ledger, not double-entry or bank-reconciled accounting. Sales order totals are a pipeline figure and do not mean that cash has been received. Crop-trial records and observations are research documentation, not evidence of efficacy. Administration edits a demo organisation profile only; authentication and role enforcement are not active. Do not claim that experimental formulations are validated fertilizer grades, proven crop treatments, certified products, or regulator-approved. Product efficacy, safety, shelf life, and nutrient grade require accredited laboratory testing, controlled field trials, and applicable Kenyan regulatory review.

## Stop the local demo

Stop the Vite window with Ctrl+C. Then, from the repository root:
```powershell
docker compose down
```
This keeps the local database volume. Do not use `docker compose down -v` unless you intentionally want to permanently delete local PostgreSQL demo data.

## Readiness checklist

- [ ] Branch is `presentation/demo-ready`.
- [ ] Docker Desktop is running.
- [ ] API health endpoint returns `status: ok`.
- [ ] Frontend opens at localhost:5173.
- [ ] Dashboard and all five presentation-stage enterprise modules load in browser demo mode and with the local API.
- [ ] Sales order status and dispatch-reference workflow is demonstrated.
- [ ] Finance entries and the consolidated report are demonstrated.
- [ ] Crop trial and observation records are demonstrated.
- [ ] Administration limitations and missing authentication are disclosed.
- [ ] Demo data is synthetic and labelled.
- [ ] AI response is tested, or AI is disclosed as offline.
- [ ] Development-only security limitations and scientific/financial caveats are described honestly.
- [ ] No production credentials or real customer data are present.
