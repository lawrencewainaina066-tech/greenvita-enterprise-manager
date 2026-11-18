from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.database import Base, engine
from app.models import entities  # noqa: F401
from app.api.routes import router


if settings.environment.lower() == "production":
    raise RuntimeError(
        "Production mode is intentionally blocked: database migrations, "
        "authentication/RBAC, audit logging and security review are not yet complete."
    )

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title=settings.app_name,
    version="0.2.0",
    description=(
        "GREENVITA enterprise development API. Experimental formulation "
        "calculations are not product specifications or regulatory approvals."
    ),
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)
app.include_router(router, prefix=settings.api_v1_prefix)


@app.get("/")
def root():
    return {
        "name": settings.app_name,
        "version": "0.2.0",
        "environment": settings.environment,
        "docs": "/docs",
        "status": "development_only",
    }
