from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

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
    version="0.4.0",
    description="GREENVITA development API with bearer-token authentication. Experimental formulation calculations are not product specifications.",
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


@app.get("/")
def root():
    return {
        "name": settings.app_name,
        "version": "0.4.0",
        "environment": settings.environment,
        "docs": "/docs",
        "status": "development_only",
    }
