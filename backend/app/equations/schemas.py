"""What the equations API accepts and returns. The contents are also saved in this form."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

PartName = Literal["explanation", "derivation", "example"]
Number = float | list[float] | list[list[float]]


class WriteRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    part: PartName
    replace: bool = False  # Write it again.


class CalculateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    inputs: dict[str, Number] = Field(max_length=10)


class Place(BaseModel):
    """Where the paper says something."""

    section: str
    page: int
    position: int


class Symbol(BaseModel):
    latex: str
    meaning: str
    size: str  # Such as "$n \\times d_k$". Empty if unknown.
    value: str  # The value in this paper, such as "64". Empty if the paper does not tell.
    place: Place | None  # Empty if the paper does not explain this symbol.


class CalculationStep(BaseModel):
    title: str
    text: str


class Explanation(BaseModel):
    latex: str  # How the model read the equation. Empty if it could not.
    unreadable: str  # What it could not read for sure.
    from_picture: bool  # False if it only had the raw text from the PDF.
    summary: str
    simple: str
    intuition: str
    symbols: list[Symbol]
    steps: list[CalculationStep]
    prerequisites: list[str]


class DerivationStep(BaseModel):
    latex: str
    reason: str
    place: Place | None  # Empty for steps that the AI added.


class Derivation(BaseModel):
    kind: Literal["derivation", "definition"]  # A definition cannot be derived.
    note: str
    assumptions: list[str]
    steps: list[DerivationStep]
    skipped: str  # Steps that were left out.


class ExampleInput(BaseModel):
    name: str
    label: str
    value: Number


class ExampleStep(BaseModel):
    name: str
    label: str
    formula: str
    value: Number  # Always from our calculator, never from the AI model.


class Example(BaseModel):
    about: str
    inputs: list[ExampleInput]
    steps: list[ExampleStep]


class PartResponse(BaseModel):
    part: PartName
    content: Explanation | Derivation | Example
    model: str
    created_at: datetime
    is_outdated: bool


class EquationResponse(BaseModel):
    parts: list[PartResponse]
