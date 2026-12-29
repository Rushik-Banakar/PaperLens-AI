"""The user's library: add papers, follow their processing, open and delete them."""

from typing import Annotated
from urllib.parse import quote, unquote
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, Request, Response, status
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import RedirectResponse

from app.api.dependencies import SignedInUser, find_visitor, not_in_demo
from app.core.config import get_demo_settings
from app.core.errors import AppError
from app.papers import service, web_import
from app.papers.schemas import (
    AddedPaperResponse,
    ArticleResponse,
    BlockResponse,
    ImportRequest,
    PaperListResponse,
    PaperResponse,
    ProgressRequest,
    Status,
)
from app.search import indexer

router = APIRouter(prefix="/papers", tags=["papers"])


@router.post(
    "",
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(not_in_demo)],
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {"application/pdf": {"schema": {"type": "string", "format": "binary"}}},
        }
    },
)
async def upload_paper(
    user: SignedInUser,
    request: Request,
    file_name: Annotated[str, Header(alias="X-File-Name", max_length=2000)] = "paper.pdf",
) -> AddedPaperResponse:
    """The body is the PDF itself. X-File-Name is URL-encoded, so any language works."""
    pdf = await _read_limited(request, service.MAX_BYTES)
    paper, existed = await run_in_threadpool(
        service.add_upload, user.id, pdf, unquote(file_name, errors="replace")
    )
    return AddedPaperResponse(paper=PaperResponse.from_paper(paper), already_existed=existed)


@router.post("/import", status_code=status.HTTP_202_ACCEPTED)
def import_paper(
    user: SignedInUser, request: ImportRequest, visitor: Annotated[str, Depends(find_visitor)]
) -> AddedPaperResponse:
    if get_demo_settings().demo_mode:
        paper, existed = web_import.import_from_arxiv(user.id, request.arxiv, visitor)
    else:
        paper, existed = service.import_from_arxiv(user.id, request.arxiv)
    return AddedPaperResponse(paper=PaperResponse.from_paper(paper), already_existed=existed)


@router.post("/{paper_id}/search-index", status_code=status.HTTP_204_NO_CONTENT)
def prepare_search(user: SignedInUser, paper_id: UUID) -> None:
    """The website asks for this after an import. Without it, the first question does it."""
    if get_demo_settings().demo_mode:  # Elsewhere, the worker does it.
        paper = service.get_paper(user.id, paper_id)
        service.check_readable(paper)
        indexer.index_paper(paper)


@router.get("")
def list_papers(
    user: SignedInUser,
    search: Annotated[str, Query(max_length=200)] = "",
    status: Status | None = None,
    sort: service.Sort = "added",
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0, le=10_000)] = 0,
) -> PaperListResponse:
    papers, total = service.list_papers(user.id, search.strip(), status, sort, limit, offset)
    return PaperListResponse(items=[PaperResponse.from_paper(p) for p in papers], total=total)


@router.get("/{paper_id}")
def get_paper(user: SignedInUser, paper_id: UUID) -> PaperResponse:
    return PaperResponse.from_paper(service.get_paper(user.id, paper_id))


@router.get("/{paper_id}/article")
def get_article(user: SignedInUser, paper_id: UUID) -> ArticleResponse:
    paper, blocks = service.get_article(user.id, paper_id)
    return ArticleResponse(
        paper=PaperResponse.from_paper(paper),
        blocks=[BlockResponse.from_block(*row) for row in blocks],
    )


@router.get("/{paper_id}/pictures/{position}", response_class=Response)
def get_picture(user: SignedInUser, paper_id: UUID, position: int) -> Response:
    return Response(
        service.get_picture(user.id, paper_id, position),
        media_type="image/png",
        headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "private, no-store"},
    )


@router.put("/{paper_id}/progress", status_code=status.HTTP_204_NO_CONTENT)
def save_progress(user: SignedInUser, paper_id: UUID, request: ProgressRequest) -> None:
    service.save_progress(user.id, paper_id, request.position, request.percent)


@router.get("/{paper_id}/pdf", response_class=Response)
def get_pdf(user: SignedInUser, paper_id: UUID) -> Response:
    paper = service.get_paper(user.id, paper_id)
    pdf = service.get_pdf(user.id, paper_id)
    if pdf is None:
        return RedirectResponse(f"https://arxiv.org/pdf/{paper.arxiv_id}")
    return Response(
        pdf,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f"inline; filename*=UTF-8''{quote(paper.file_name, safe='')}",
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, no-store",
        },
    )


@router.post("/{paper_id}/cancel")
def cancel(user: SignedInUser, paper_id: UUID) -> PaperResponse:
    return PaperResponse.from_paper(service.cancel(user.id, paper_id))


@router.post(
    "/{paper_id}/retry",
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(not_in_demo)],
)
def retry(user: SignedInUser, paper_id: UUID) -> PaperResponse:
    return PaperResponse.from_paper(service.retry(user.id, paper_id))


@router.delete("/{paper_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_paper(user: SignedInUser, paper_id: UUID) -> None:
    service.delete_paper(user.id, paper_id)


async def _read_limited(request: Request, limit: int) -> bytes:
    """Stop reading as soon as the file is too large, instead of storing all of it first."""
    content = bytearray()
    async for chunk in request.stream():
        content += chunk
        if len(content) > limit:
            raise AppError(413, "FILE_TOO_LARGE", "This PDF is larger than 25 MB.")
    return bytes(content)
