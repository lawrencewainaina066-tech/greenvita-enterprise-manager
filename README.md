# GREENVITA Enterprise Manager

A full-stack starter for an organic fertilizer enterprise management platform.

Includes a React + TypeScript web interface, FastAPI backend, PostgreSQL development setup, Tauri desktop shell, experimental formulation calculator, and architecture notes.

## Quick start
1. Copy `.env.example` to `.env`.
2. Run `docker compose up --build -d` from the repository root.
3. In `apps/web`, run `npm install` then `npm run dev`.
4. Open `http://localhost:5173`; API docs are at `http://localhost:8000/docs`.

## Important
This is a development starter, not a production-certified ERP. Authentication, access control, migrations, audit logging, traceability, security hardening, and operational testing remain to be completed. All fertilizer formulations are experimental and require laboratory testing, field validation, and regulatory review before commercial claims or release.