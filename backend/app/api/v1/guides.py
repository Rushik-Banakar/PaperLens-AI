"""Research-to-Code: from a paper to a plan and example code."""

import json
from collections.abc import AsyncIterator
from uuid import UUID

import anyio
from fastapi import APIRouter
from fastapi.concurrency import iterate_in_threadpool, run_in_threadpool
from fastapi.responses import StreamingResponse

from app.api.dependencies import SignedInUser
from app.guides import service
from app.guides.models import CodePart
from app.guides.prompt import VERSION
from app.guides.schemas import (
    CodeResponse,
    GuidePart,
    GuideRequest,
    RepositoriesPart,
    RoadmapPart,
    StepRequest,
    ValidationPart,
    WriteRequest,
)

router = APIRouter(prefix="/papers/{paper_id}/code", tags=["research-to-code"])


@router.get("")
def get_code(user: SignedInUser, paper_id: UUID) -> CodeResponse:
    """Everything that was already written. Never asks the AI."""
    paper, parts = service.get_all(user.id, paper_id)
    by_name = {part.part: part for part in parts}

    def read(name, response):
        return _to_part(by_name[name], response) if name in by_name else None

    return CodeResponse(
        title=paper.title,
        arxiv_id=paper.arxiv_id,
        roadmap=read("roadmap", RoadmapPart),
        guides=[_to_guide(part) for part in parts if part.part.startswith("guide:")],
        validation=read("validation", ValidationPart),
        repositories=read("repositories", RepositoriesPart),
    )


@router.post("/roadmap")
def write_roadmap(user: SignedInUser, paper_id: UUID, request: WriteRequest) -> RoadmapPart:
    """Replacing a roadmap also deletes its guides."""
    return _to_part(service.write_roadmap(user.id, paper_id, request.replace), RoadmapPart)


@router.post("/steps")
def add_step(user: SignedInUser, paper_id: UUID, request: StepRequest) -> RoadmapPart:
    return _to_part(service.add_step(user.id, paper_id, request.title), RoadmapPart)


@router.post("/validation")
def write_validation(user: SignedInUser, paper_id: UUID, request: WriteRequest) -> ValidationPart:
    return _to_part(service.write_validation(user.id, paper_id, request.replace), ValidationPart)


@router.post("/repositories")
def find_repositories(user: SignedInUser, paper_id: UUID) -> RepositoriesPart:
    """Looks for links in the paper and on arXiv, and asks GitHub about them."""
    return _to_part(service.look_for_repositories(user.id, paper_id), RepositoriesPart)


@router.post("/guides", response_class=StreamingResponse)
def write_guide(user: SignedInUser, paper_id: UUID, request: GuideRequest) -> StreamingResponse:
    """Answers with "server-sent events". The types are "stage", "text" (a piece of the code),
    and at the end "done" or "failed". To stop, close the connection.
    """
    job = service.accept(user.id, paper_id, request.step)
    return StreamingResponse(
        _send(job, request.replace),
        media_type="text/event-stream",
        # "no-transform" stops the web server from collecting the text to compress it.
        headers={"Cache-Control": "no-cache, no-transform", "X-Accel-Buffering": "no"},
    )


async def _send(job: service.Job, replace: bool) -> AsyncIterator[str]:
    events = service.write_guide(job, replace)
    try:
        async for event in iterate_in_threadpool(events):
            if "guide" in event:
                event = event | {"guide": _to_guide(event["guide"]).model_dump(mode="json")}
            yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
    finally:
        job.stop.set()  # Also when the browser has gone.
        with anyio.CancelScope(shield=True):
            await run_in_threadpool(events.close)


def _to_guide(part: CodePart) -> GuidePart:
    return _to_part(part, GuidePart, step=part.part.removeprefix("guide:"))


def _to_part(part: CodePart, response, **more):
    return response(
        content=part.content,
        model=part.model,
        created_at=part.created_at,
        is_outdated=part.model is not None and part.version != VERSION,
        **more,
    )
