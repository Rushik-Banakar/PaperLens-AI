"""Parts of the JSON answers that several features ask for. Models do not always follow the
instructions exactly, so these accept small differences.
"""

from typing import Annotated

from pydantic import AfterValidator, BaseModel, BeforeValidator, ConfigDict


class Answer(BaseModel):
    model_config = ConfigDict(extra="ignore")


def _shorten(limit: int) -> AfterValidator:
    def run(text: str) -> str:
        text = " ".join(text.split())
        return text if len(text) <= limit else text[:limit].rsplit(" ", 1)[0] + "…"

    return AfterValidator(run)


def to_text(value: object) -> object:
    """Models write null for "nothing", and 64 instead of "64"."""
    if value is None:
        return ""
    return str(value) if isinstance(value, int | float) else value


def to_list(value: object) -> object:
    """Models write one item without a list around it, or null for "nothing"."""
    if value is None or value == "":
        return []
    return value if isinstance(value, list) else [value]


Text = Annotated[str, BeforeValidator(to_text), _shorten(1200)]
Short = Annotated[str, BeforeValidator(to_text), _shorten(120)]
Texts = Annotated[list[Text], BeforeValidator(to_list)]
