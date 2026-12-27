"""Entry point of the PaperLens AI backend."""

import logging
import threading
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI

from app.api.dependencies import require_trusted_origin, require_website
from app.api.v1.accounts import router as accounts_router
from app.api.v1.chat import router as chat_router
from app.api.v1.comparisons import router as comparisons_router
from app.api.v1.concepts import router as concepts_router
from app.api.v1.demo import router as demo_router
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
from app.core.config import get_demo_settings
from app.core.errors import install_error_handling
from app.search import local_models


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    if get_demo_settings().demo_mode:
        # Load slow parts while the visitor still looks at the first page.
        threading.Thread(target=_warm_up, daemon=True).start()
    yield


def _warm_up() -> None:
    try:
        local_models.embed_question("hello")
        import app.chat.flow
        import app.guides.flow  # noqa: F401
    except Exception:  # The first question then tries again.
        logging.getLogger(__name__).exception("Warming up failed")


app = FastAPI(
    title="PaperLens AI API",
    version="0.1.0",
    lifespan=lifespan,
    dependencies=[Depends(require_website), Depends(require_trusted_origin)],
)
install_error_handling(app)
app.include_router(health_router, prefix="/api/v1")
app.include_router(accounts_router, prefix="/api/v1")
app.include_router(demo_router, prefix="/api/v1")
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
