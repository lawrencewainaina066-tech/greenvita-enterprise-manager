# Public deployment readiness

## Current deployment
- Frontend: Cloudflare Pages at https://greenvita-enterprise-manager.pages.dev
- Source: GitHub main branch
- Frontend build: Vite, root directory `apps/web`, command `npm run build`, output `dist`
- API: not publicly deployed
- AI: local Ollama only; not available to Cloudflare visitors
- Frontend must remain in demonstration mode until a protected API is deployed.

## Free-tier strategy
Cloudflare Pages can host the static frontend at no charge within its free-plan limits. A free application host may be used for a backend proof-of-concept, but free instances can sleep, have resource limits, and may change their terms. Do not promise uninterrupted service.

Do not place permanent operational records in an expiring or non-backed-up free database. Keep development records in the existing local database until a persistent database with backups is selected.

## Required before public API deployment
The API currently exposes write operations without authentication and intentionally blocks `ENVIRONMENT=production`. Do not remove that guard or deploy the current API publicly as a live business system.

Required work:
1. Add authentication with secure password hashing, session/token expiry and recovery.
2. Add role-based access control and enforce permissions on every read/write route.
3. Add tenant/workspace scoping if multiple organisations will use the service.
4. Add append-only audit events for sensitive changes, including actor, timestamp, action, record and reason.
5. Add rate limits, request-size limits, secure headers, trusted-host settings and production CORS allow-list.
6. Review secret management; generate a strong JWT secret outside source control.
7. Configure a persistent database, automated backups and a tested restore procedure.
8. Review migrations against a clean database and an existing database.
9. Add monitoring, error reporting and dependency/security scanning.
10. Complete an independent security review and verify restore, access-control and API tests.

## Backend hosting configuration (after security gate)
- Build context / root: `backend`
- Dockerfile: `backend/Dockerfile`
- Container must bind to `0.0.0.0` and the host-provided `PORT`.
- Set `DATABASE_URL` to the managed persistent database URL.
- Set `ENVIRONMENT=production` only after the production guard is deliberately removed through a reviewed security release.
- Set `CORS_ORIGINS=https://greenvita-enterprise-manager.pages.dev` (plus any verified custom domain).
- Set a strong randomly generated `JWT_SECRET_KEY`.
- Keep `AI_PROVIDER=disabled` until a hosted provider is deliberately configured. Do not point cloud services to a developer's `localhost`, private LAN, or exposed Ollama port.
- Configure the frontend build variable `VITE_API_URL=https://<verified-api-host>/api/v1` only after the API is live and protected.

## Current feature truth
Implemented development workflows: dashboard totals, biomass harvest capture, inventory registration and movements, production batch records and status history, quality result capture, experimental GV-001 biomass calculation, read-only AI adapter.

Roadmap placeholders: Research & Crop Trials, Sales & Distribution, Finance, Reports, Administration. A navigation entry is not evidence that a module is implemented.

## Scientific and operational controls
Formulation calculations are research estimates only. They do not establish nutrient analysis, crop efficacy, safety, shelf life or regulatory compliance. Require measured inputs, controlled trials, accredited laboratory testing and applicable Kenyan regulatory review before commercial claims or batch release.
