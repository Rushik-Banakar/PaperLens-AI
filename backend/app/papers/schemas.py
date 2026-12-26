"""What the papers API accepts and returns."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.papers import problems
from app.papers.models import Block, Paper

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
    last_read_at: datetime | None
    read_position: int
    read_percent: int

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
            last_read_at=paper.last_read_at,
            read_position=paper.read_position,
            read_percent=paper.read_percent,
        )


class AddedPaperResponse(BaseModel):
    paper: PaperResponse
    already_existed: bool


class PictureSize(BaseModel):
    width: int
    height: int


class BlockResponse(BaseModel):
    position: int
    kind: str
    level: int | None
    text: str
    caption: str
    page: int
    picture: PictureSize | None  # The picture itself: /papers/{id}/pictures/{position}

    @classmethod
    def from_block(cls, block: Block, width: int | None, height: int | None) -> "BlockResponse":
        return cls(
            position=block.position,
            kind=block.kind,
            level=block.level,
            text=block.text,
            caption=block.caption,
            page=block.page,
            picture=PictureSize(width=width, height=height) if width and height else None,
        )


class ArticleResponse(BaseModel):
    paper: PaperResponse
    blocks: list[BlockResponse]


class ProgressRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    position: int = Field(ge=0, le=20_000)
    percent: int = Field(ge=0, le=100)


class PaperListResponse(BaseModel):
    items: list[PaperResponse]
    total: int
