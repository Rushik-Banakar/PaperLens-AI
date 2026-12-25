"""Run reading work in a separate process, which can be stopped at any time.

A bad PDF can hang, crash or use too much memory. Then only the helper process dies.
"""

import multiprocessing
import time
from collections.abc import Callable

from parser.common import Rejected

_spawn = multiprocessing.get_context("spawn")


class HelperFailed(Exception):
    """The helper crashed, ran out of time or could not read the PDF."""


class Helper:
    def __init__(self, make_function: Callable[[], Callable[[bytes], object]]):
        self._make_function = make_function
        self._process = None
        self._pipe = None

    @property
    def is_running(self) -> bool:
        return self._process is not None

    def ask(self, pdf: bytes, seconds: float, is_cancelled: Callable[[], bool]):
        """Return the answer, or stop the helper when time is up or nobody is waiting."""
        if self._process is None:
            self._start()
        deadline = time.monotonic() + seconds
        try:
            self._pipe.send_bytes(pdf)
            while not self._pipe.poll(0.5):
                if is_cancelled():
                    raise HelperFailed("cancelled")
                if time.monotonic() > deadline:
                    raise HelperFailed("out of time")
            status, value = self._pipe.recv()
        except HelperFailed:
            self.stop()
            raise
        except (EOFError, OSError):
            self.stop()
            raise HelperFailed("crashed") from None
        if status == "rejected":
            raise Rejected(value)
        if status == "failed":
            raise HelperFailed(value)
        return value

    def stop(self) -> None:
        if self._process is not None:
            self._process.kill()
            self._process.join()
            self._pipe.close()
            self._process = self._pipe = None

    def _start(self) -> None:
        self._pipe, other_end = _spawn.Pipe()
        arguments = (other_end, self._make_function)
        self._process = _spawn.Process(target=_work, args=arguments, daemon=True)
        self._process.start()
        other_end.close()  # So that we notice when the helper dies.


def _work(pipe, make_function) -> None:
    function = make_function()
    while True:
        pdf = pipe.recv_bytes()
        try:
            answer = ("ok", function(pdf))
        except Rejected as error:
            answer = ("rejected", error.code)
        except Exception as error:  # Report any problem instead of crashing.
            answer = ("failed", type(error).__name__)
        pipe.send(answer)
