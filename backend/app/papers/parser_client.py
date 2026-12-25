"""Talks to the sealed parser container (see parser/parser/server.py).

The parser handles files from strangers, so its answers are checked like user input.
"""

import json
import os
import select
import socket
import time
from collections.abc import Callable
from typing import Annotated, Literal

from pydantic import Base64Bytes, BaseModel, Field, StringConstraints, ValidationError

MAX_ANSWER_BYTES = 200 * 1024 * 1024
PNG_START = b"\x89PNG\r\n\x1a\n"

# PostgreSQL text cannot hold a zero byte.
SafeText = Annotated[str, StringConstraints(max_length=50_000, pattern=r"^[^\x00]*$")]


class ParserFailed(Exception):
    """The parser did not answer, or its answer makes no sense."""


class PdfRejected(Exception):
    """The PDF cannot be used. The code is one of problems.MESSAGES."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


class Stopped(Exception):
    """The caller does not need the answer any more."""


class CheckResult(BaseModel):
    page_count: int = Field(ge=1, le=50)


class ParsedPicture(BaseModel):
    png: Base64Bytes
    width: int = Field(ge=1, le=10_000)
    height: int = Field(ge=1, le=10_000)


class ParsedBlock(BaseModel):
    kind: Literal[
        "title",
        "heading",
        "paragraph",
        "list_item",
        "equation",
        "table",
        "figure",
        "code",
        "footnote",
    ]
    level: int | None = Field(ge=1, le=6)
    text: SafeText
    caption: SafeText
    page: int = Field(ge=1, le=50)
    picture: ParsedPicture | None


class ReadResult(BaseModel):
    method: Literal["structured", "basic"]
    blocks: list[ParsedBlock] = Field(min_length=1, max_length=20_000)


class ParserClient:
    def __init__(self, path: str | None = None):
        self._path = path or os.environ.get("PARSER_SOCKET", "/run/parser/parser.sock")

    def check(self, pdf: bytes, keep_going: Callable[[], bool]) -> CheckResult:
        return self._ask("check", pdf, keep_going, CheckResult)

    def read(self, pdf: bytes, keep_going: Callable[[], bool]) -> ReadResult:
        result = self._ask("read", pdf, keep_going, ReadResult)
        if any(b.picture and not b.picture.png.startswith(PNG_START) for b in result.blocks):
            raise ParserFailed("A picture is not a PNG")
        return result

    def _ask(self, action: str, pdf: bytes, keep_going, answer_type):
        try:
            with self._connect() as connection:
                header = json.dumps({"action": action, "size": len(pdf)})
                connection.sendall(header.encode() + b"\n" + pdf)
                # Leaving this block closes the connection, which tells the parser to stop.
                self._wait(connection, keep_going)
                with connection.makefile("rb") as stream:
                    size = int.from_bytes(stream.read(8), "big")
                    if not 0 < size <= MAX_ANSWER_BYTES:
                        raise ParserFailed("The answer has an unexpected size")
                    data = stream.read(size)
            answer = json.loads(data)
            if isinstance(answer, dict) and "error" in answer:
                raise PdfRejected(str(answer["error"]))
            return answer_type.model_validate(answer)
        except (OSError, ValidationError, ValueError) as error:
            raise ParserFailed(type(error).__name__) from None

    def _connect(self) -> socket.socket:
        connection = socket.socket(socket.AF_UNIX)
        connection.settimeout(60)
        try:
            connection.connect(self._path)
        except OSError:
            connection.close()
            raise
        return connection

    @staticmethod
    def _wait(connection: socket.socket, keep_going) -> None:
        next_check = time.monotonic()
        while not select.select([connection], [], [], 1)[0]:
            if time.monotonic() >= next_check:
                if not keep_going():
                    raise Stopped
                next_check = time.monotonic() + 3
