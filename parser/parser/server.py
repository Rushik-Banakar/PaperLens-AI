"""Answers requests from the worker through a local socket file.

This container has no network, no passwords and no database access. Only PDF bytes come
in, and only text and pictures go out.

Request:  one JSON line {"action": "check" | "read", "size": <bytes>}, then the PDF.
Response: 8 bytes with the length, then JSON.
"""

import json
import logging
import os
import select
import socket
import sys
import time
from pathlib import Path

from parser.common import MAX_BYTES, Rejected
from parser.helper import Helper, HelperFailed

SOCKET_PATH = os.environ.get("PARSER_SOCKET", "/run/parser/parser.sock")
CHECK_SECONDS = 60
BASIC_SECONDS = 180
# Enough for slow laptops: loading the models alone can take three minutes.
STRUCTURED_SECONDS = 900
# The models use more than 1 GB of memory, so do not keep them when nobody needs them.
KEEP_MODELS_SECONDS = 300

logger = logging.getLogger("parser")


def make_checker():
    from parser.checks import check

    return check


def make_basic_reader():
    from parser.basic import read_basic

    return read_basic


def make_structured_reader():
    from parser.structured import StructuredReader

    return StructuredReader().read


class Parser:
    def __init__(self, make_reader=make_structured_reader):
        self._structured = Helper(make_reader)
        self._last_used = 0.0

    def check(self, pdf: bytes, is_cancelled) -> dict:
        return self._ask_once(make_checker, pdf, CHECK_SECONDS, is_cancelled)

    def read(self, pdf: bytes, is_cancelled) -> dict:
        try:
            blocks = self._structured.ask(pdf, STRUCTURED_SECONDS, is_cancelled)
            method = "structured"
        except HelperFailed as error:
            if is_cancelled():
                raise
            logger.warning("Main reader failed (%s). Using the backup reader.", error)
            self._structured.stop()  # Free its memory first.
            blocks = self._ask_once(make_basic_reader, pdf, BASIC_SECONDS, is_cancelled)
            method = "basic"
        self._last_used = time.monotonic()
        if not blocks:
            raise Rejected("NO_TEXT")
        return {"method": method, "blocks": blocks}

    def rest(self) -> None:
        idle = time.monotonic() - self._last_used
        if self._structured.is_running and idle > KEEP_MODELS_SECONDS:
            logger.info("Unloading the models to free memory")
            self._structured.stop()

    @staticmethod
    def _ask_once(make_function, pdf, seconds, is_cancelled):
        helper = Helper(make_function)
        try:
            return helper.ask(pdf, seconds, is_cancelled)
        finally:
            helper.stop()


def answer(client: socket.socket, parser: Parser) -> None:
    client.settimeout(30)
    with client.makefile("rb") as stream:
        header = json.loads(stream.readline(200))
        size = header["size"]
        if not 0 < size <= MAX_BYTES:
            raise ValueError("Unexpected size")
        pdf = stream.read(size)
    if len(pdf) != size:
        return

    def is_cancelled() -> bool:
        """The worker sends nothing more, so new data can only mean "connection closed"."""
        return bool(select.select([client], [], [], 0)[0])

    try:
        action = {"check": parser.check, "read": parser.read}[header["action"]]
        response = action(pdf, is_cancelled)
    except Rejected as error:
        response = {"error": error.code}
    except HelperFailed:
        response = {"error": "PARSER_FAILED"}
    data = json.dumps(response, ensure_ascii=False).encode()
    client.sendall(len(data).to_bytes(8, "big") + data)


def serve() -> None:
    Path(SOCKET_PATH).unlink(missing_ok=True)
    parser = Parser()
    with socket.socket(socket.AF_UNIX) as server:
        server.bind(SOCKET_PATH)
        os.chmod(SOCKET_PATH, 0o600)
        server.listen()
        server.settimeout(30)
        logger.info("Ready")
        while True:
            try:
                client, _ = server.accept()
            except TimeoutError:
                parser.rest()
                continue
            with client:
                try:
                    answer(client, parser)
                except (OSError, ValueError, KeyError, TypeError) as error:
                    logger.warning("Request failed: %s", type(error).__name__)


if __name__ == "__main__":
    logging.basicConfig(stream=sys.stdout, level=logging.INFO, format="%(message)s")
    serve()
