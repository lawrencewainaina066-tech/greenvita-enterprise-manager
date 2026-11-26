from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.core.config import settings
from app.api.auth import router as auth_router
from app.api.routes import public_router, router


if settings.environment.lower() == "production":
    issues = settings.production_security_issues()
    raise RuntimeError(
        "Production startup is intentionally disabled. "
        + ("Configuration issues: " + "; ".join(issues) + ". " if issues else "")
        + "Enable production only after frontend authentication, database migration review, "
        "deployment secrets, CI security tests and a documented security review are complete."
    )

app = FastAPI(
    title=settings.app_name,
    version="0.5.0",
    description="GREENVITA unified application: React frontend and authenticated API served from one origin. Experimental formulation calculations are not product specifications.",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
    allow_headers=["*"],
)
app.include_router(public_router, prefix=settings.api_v1_prefix)
app.include_router(auth_router, prefix=settings.api_v1_prefix)
app.include_router(router, prefix=settings.api_v1_prefix)


@app.get("/", include_in_schema=False)
def root():
    frontend_index = Path(__file__).resolve().parents[1] / "static" / "index.html"
    if frontend_index.is_file():
        from fastapi.responses import FileResponse
        return FileResponse(frontend_index)
    return {
        "name": settings.app_name,
        "version": "0.5.0",
        "environment": settings.environment,
        "status": "development_only",
        "message": "Frontend build not found. Run the unified Docker build to serve the web application.",
    }


static_dir = Path(__file__).resolve().parents[1] / "static"
if static_dir.is_dir():
    app.mount("/", StaticFiles(directory=static_dir, html=True), name="frontend")
