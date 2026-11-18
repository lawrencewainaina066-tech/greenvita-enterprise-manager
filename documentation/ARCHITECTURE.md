# Architecture decisions

## Application topology
The React/TypeScript frontend is shared by browser and Tauri desktop clients. Both communicate with the FastAPI service. PostgreSQL is the system of record. The desktop app must not create a separate authoritative database.

## Data integrity
- Measurements retain explicit units.
- Biomass dry matter percentage is derived from measured fresh and dry weights.
- Formulations are versioned; approved versions are immutable.
- Each production batch must be linked to the actual inventory lots consumed before full traceability is considered complete.
- Lab results retain method, unit, laboratory and sample/batch linkage.
- Quality release is a human-authorised workflow; AI cannot release a batch.

## Scientific integrity
GV-001 is an experimental extraction recipe. Calculated feedstock quantities are not proof of finished-product NPK grade, efficacy, safety, shelf life or regulatory compliance. Those require validated methods, laboratory testing and field trials.

## Production hardening still required
Authentication endpoints, account lifecycle, MFA, fine-grained RBAC, immutable audit log, Alembic migrations, inventory movement ledger, file storage, background tasks, observability, backups, restore tests, rate limits and security review must be completed before production deployment.
