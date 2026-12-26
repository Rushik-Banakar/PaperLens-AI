"""What the summary API accepts and returns."""

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

Part = Annotated[str, StringConstraints(pattern=r"^(problem|approach|outcome|section-\d{1,5})$")]
Topic = Literal[
    "overview",
    "problem",
    "motivation",
    "gaps",
    "method",
    "architecture",
    "data",
    "results",
    "contributions",
    "limitations",
    "future",
    "summary",
]


class SummarizeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    part: Part
    replace: bool = Field(False, description="Write it again, even if it is already saved")


class SummarySource(BaseModel):
    section: str
    page: int
    position: int


class SummaryItem(BaseModel):
    topic: Topic
    text: str  # Empty when the paper does not say anything about this topic.
    sources: list[SummarySource]


class SummaryPart(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    part: str
    items: list[SummaryItem]
    coverage: int
    model: str
    created_at: datetime
    is_outdated: bool  # Written with an older version of our prompt.


class SectionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    part: str
    title: str
    page: int
    position: int


class SummaryResponse(BaseModel):
    parts: list[SummaryPart]
    sections: list[SectionResponse]
