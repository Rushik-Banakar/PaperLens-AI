"""Entry point of the PaperLens AI backend."""

from fastapi import Depends, FastAPI

from app.api.dependencies import require_trusted_origin
from app.api.v1.accounts import router as accounts_router
from app.api.v1.chat import router as chat_router
from app.api.v1.comparisons import router as comparisons_router
from app.api.v1.concepts import router as concepts_router
from app.api.v1.discovery import router as discovery_router
from app.api.v1.equations import router as equations_router
from app.api.v1.figures import router as figures_router
from app.api.v1.graph import router as graph_router
from app.api.v1.guides import router as guides_router
from app.api.v1.health import router as health_router
from app.api.v1.memory import router as memory_router
from app.api.v1.notes import router as notes_router
from app.api.v1.papers import router as papers_router
from app.api.v1.summaries import router as summaries_router
from app.core.errors import install_error_handling

app = FastAPI(
    title="PaperLens AI API",
    version="0.1.0",
    dependencies=[Depends(require_trusted_origin)],
)
install_error_handling(app)
app.include_router(health_router, prefix="/api/v1")
app.include_router(accounts_router, prefix="/api/v1")
app.include_router(papers_router, prefix="/api/v1")
app.include_router(notes_router, prefix="/api/v1")
app.include_router(concepts_router, prefix="/api/v1")
app.include_router(chat_router, prefix="/api/v1")
app.include_router(summaries_router, prefix="/api/v1")
app.include_router(equations_router, prefix="/api/v1")
app.include_router(figures_router, prefix="/api/v1")
app.include_router(discovery_router, prefix="/api/v1")
app.include_router(comparisons_router, prefix="/api/v1")
app.include_router(graph_router, prefix="/api/v1")
app.include_router(memory_router, prefix="/api/v1")
app.include_router(guides_router, prefix="/api/v1")
