"""What the papers API accepts and returns."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.papers import problems
from app.papers.models import Paper

Status = Literal["queued", "processing", "ready", "partial", "failed", "canceled"]


class ImportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    arxiv: str = Field(min_length=1, max_length=200)  # A link or an ID such as 1706.03762.


class PaperResponse(BaseModel):
    id: UUID
    title: str
    authors: list[str]
    file_name: str
    arxiv_id: str | None
    byte_count: int
    page_count: int | None
    created_at: datetime
    status: Status
    stage: Literal["checking", "reading", "saving"] | None
    problem: str | None  # A sentence for the user.
    can_retry: bool

    @classmethod
    def from_paper(cls, paper: Paper) -> "PaperResponse":
        return cls(
            id=paper.id,
            title=paper.title,
            authors=paper.authors,
            file_name=paper.file_name,
            arxiv_id=paper.arxiv_id,
            byte_count=paper.byte_count,
            page_count=paper.page_count,
            created_at=paper.created_at,
            status=paper.status,
            stage=paper.stage,
            problem=problems.MESSAGES.get(paper.problem),
            can_retry=problems.can_retry(paper.status, paper.problem),
        )


class AddedPaperResponse(BaseModel):
    paper: PaperResponse
    already_existed: bool


class PaperListResponse(BaseModel):
    items: list[PaperResponse]
    total: int
