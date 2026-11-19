from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.api.auth import router as auth_router
from app.api.routes import public_router, router


if settings.environment.lower() == "production":
    raise RuntimeError(
        "Production mode remains blocked until security tests, frontend authentication, "
        "database review, deployment secrets and a security review are completed."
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
