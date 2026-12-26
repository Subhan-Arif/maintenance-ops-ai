
from fastapi import FastAPI

from maintenanceops.core.config import settings


app = FastAPI(
    title=settings.app_name,
    description="AI-powered property maintenance operations agent",
    version="0.1.0",
    debug=settings.debug,
)


@app.get("/")
def root():
    return {
        "message": f"Welcome to {settings.app_name}",
        "status": "running",
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "application": settings.app_name,
        "environment": settings.app_env,
    }
