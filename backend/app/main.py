"""Entry point of the PaperLens AI backend."""

from fastapi import FastAPI

from app.api.v1.health import router as health_router

app = FastAPI(title="PaperLens AI API", version="0.1.0")
app.include_router(health_router, prefix="/api/v1")
