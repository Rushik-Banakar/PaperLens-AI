"""The only place that talks to an AI provider.

It checks the user's consent and daily limit, uses only the models listed here (all on
Groq's free plan) and records every call. There is no paid fallback: when the free quota
is used up, the user sees a message instead.
"""

import base64
import json
import logging
import math
import re
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import timedelta
from typing import TypeVar
from uuid import UUID

import httpx2
from pydantic import BaseModel, ValidationError
from sqlalchemy import func, select, text
from sqlalchemy.exc import OperationalError

from app.accounts.service import has_ai_consent
from app.ai.models import AiCall
from app.core.config import get_ai_settings, get_demo_settings
from app.core.errors import AppError
from app.infrastructure.database import owner_session

logger = logging.getLogger(__name__)
Answer = TypeVar("Answer", bound=BaseModel)
Result = TypeVar("Result")

URL = "https://api.groq.com/openai/v1/chat/completions"
CALLS_PER_DAY = 60  # Per user. The free plan allows 100 per model for the whole app.
DEMO_CALLS_PER_DAY = 12  # Per guest of the online demo.
TIMEOUT = 10
STREAM_SECONDS = 60  # The longest that writing one answer may take.
DEFAULT_PAUSE = 60  # Seconds, when the provider does not say how long to wait.


@dataclass(frozen=True)
class Model:
    name: str
    options: dict = field(default_factory=dict)
    can_see: bool = False


# The others are only used when the ones before them fail, and not for tasks with "best_only".
# Each has its own free quota.
MODELS = (
    Model("qwen/qwen3.8-27b", can_see=True),
    # Without "low", these can use their whole answer budget on thinking (see POC-03).
    Model("openai/gpt-oss-120b", {"reasoning_effort": "low"}),
    Model("openai/gpt-oss-20b", {"reasoning_effort": "low"}),
)
# When the whole service has problems, a third try would only use up time and the user's limit.
MOST_FAILURES = 2

# Groq answers with status 400 if the model's JSON is broken.
BROKEN_JSON = ("http_400", "invalid_answer")
_paused_until: dict[str, float] = {}  # Models whose free quota is used up for now.


@dataclass(frozen=True)
class Picture:
    """A PNG for models that can see. They get these instructions instead of the normal ones."""

    png: bytes
    instructions: str
    # The other models cannot help much with a picture, so it can be worth waiting this many
    # seconds until the free quota of one that can see is available again.
    patience: float = 0


class _CallFailed(Exception):
    def __init__(self, outcome: str):
        super().__init__(outcome)
        self.outcome = outcome


def ask(
    user_id: UUID,
    task: str,
    instructions: str,
    content: str,
    answer_type: type[Answer],
    timeout: float = TIMEOUT,
    max_tokens: int = 1000,
    picture: Picture | None = None,
    patience: float = 0,
    best_only: bool = False,
) -> tuple[Answer, str]:
    """Ask for a JSON answer. Returns the checked answer and the name of the model.

    "patience" is how many seconds to wait for the better model if its free quota is used up.
    "best_only" is for tasks where the other models make too many mistakes: rather no answer.
    """

    def call(model: Model, usage: dict[str, int]) -> Answer:
        if picture and model.can_see:
            data = base64.b64encode(picture.png).decode()
            parts = [
                {"type": "text", "text": content},
                {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{data}"}},
            ]
            request = _request(model, picture.instructions, parts)
        else:
            request = _request(model, instructions, content)
        request["max_completion_tokens"] = max_tokens
        request["response_format"] = {"type": "json_object"}
        with new_client() as client:
            response = client.post(URL, json=request, headers=_headers(), timeout=timeout)
        text = _rejected_answer(response)
        if text is None:
            _check_status(model, response)
            body = response.json()
            usage.update(body.get("usage") or {})
            text = body["choices"][0]["message"]["content"]
        return answer_type.model_validate_json(repair_backslashes(text))

    if picture:
        patience = picture.patience
    return _try_models(user_id, task, call, patience=patience, best_only=best_only)


def write(
    user_id: UUID,
    task: str,
    instructions: str,
    content: str,
    on_text: Callable[[str], bool],
    max_tokens: int = 1000,
    patience: float = 0,
    best_only: bool = False,
) -> str:
    """Let a model write text, and pass on each piece at once. Returns the name of the model.

    "on_text" returns False to stop early. Another model can only help out before the
    first piece: after that, the user has already seen the beginning of an answer.
    "patience" and "best_only" are the same as in "ask".
    """
    has_begun = False

    def call(model: Model, usage: dict[str, int]) -> None:
        nonlocal has_begun
        request = _request(model, instructions, content)
        request |= {"stream": True, "stream_options": {"include_usage": True}}
        request["max_completion_tokens"] = max_tokens
        deadline = time.monotonic() + STREAM_SECONDS
        with (
            new_client() as client,
            client.stream("POST", URL, json=request, headers=_headers()) as response,
        ):
            _check_status(model, response)
            for line in response.iter_lines():
                if not line.startswith("data:") or line == "data: [DONE]":
                    continue
                event = json.loads(line.removeprefix("data:"))
                if "error" in event:
                    raise _CallFailed("stream_error")
                usage.update(event.get("usage") or {})
                choices = event.get("choices") or [{}]
                if piece := (choices[0].get("delta") or {}).get("content"):
                    has_begun = True
                    if not on_text(piece):
                        return
                if time.monotonic() > deadline:
                    raise _CallFailed("timeout")
        if not has_begun:
            raise _CallFailed("invalid_answer")

    _, model_name = _try_models(
        user_id,
        task,
        call,
        may_try_next=lambda: not has_begun,
        patience=patience,
        best_only=best_only,
    )
    return model_name


def can_see(model_name: str) -> bool:
    return any(model.can_see for model in MODELS if model.name == model_name)


def repair_backslashes(text: str) -> str:
    r"""Models often write "\sqrt" in JSON, where it must be "\\sqrt".

    "\frac" and "\beta" are even worse: JSON reads their first letters as control characters.
    Nobody needs those in our answers, so before a letter, a single backslash is LaTeX. Only
    "\n" can really be a new line, so it must be followed by the rest of a command.
    """

    def repair(match: re.Match) -> str:
        found = match[0]
        if found[1] in '"\\/' or re.fullmatch(r"\\u[0-9a-fA-F]{4}", found):
            return found
        if found[1] == "n" and not re.fullmatch(r"\\n(?:abla|eq|eg|e|u|mid|i|otin)", found):
            return found
        return "\\" + found

    return re.sub(r"\\(?:u[0-9a-fA-F]{4}|[A-Za-z]+|.)", repair, text, flags=re.DOTALL)


def check_allowed(user_id: UUID) -> None:
    """Report early what would stop every AI request of this user."""
    if not get_ai_settings().groq_api_key:
        raise AppError(503, "AI_NOT_SET_UP", "AI features are not set up on this server.")
    if not has_ai_consent(user_id):
        raise AppError(
            403,
            "CONSENT_REQUIRED",
            "AI features send short passages of your paper to an external AI service. "
            "You can allow this in Settings.",
        )
    _check_daily_limit(user_id)


@contextmanager
def one_at_a_time(user_id: UUID, task: str, busy_message: str) -> Iterator[None]:
    """Let each user do this one at a time.

    So two equal requests never use the free quota twice, and nobody can get past the daily
    limit with many requests at once. The database releases the lock when the transaction
    ends, even after a crash.
    """
    with owner_session(user_id) as db:
        db.execute(text("SET LOCAL lock_timeout = '15s'"))
        try:
            db.execute(
                text("SELECT pg_advisory_xact_lock(hashtextextended(:name, 0))"),
                {"name": f"{task}:{user_id}"},
            )
        except OperationalError:
            raise AppError(429, "AI_BUSY", busy_message, retry_after=5) from None
        yield


def _try_models(
    user_id: UUID,
    task: str,
    call: Callable[[Model, dict[str, int]], Result],
    may_try_next: Callable[[], bool] = lambda: True,
    patience: float = 0,
    best_only: bool = False,
) -> tuple[Result, str]:
    check_allowed(user_id)
    models = MODELS[:1] if best_only else MODELS
    is_patient = patience > 0
    failures = 0
    for model in models:
        if failures == MOST_FAILURES:
            break
        for _ in range(3):  # Again only after waiting, or if a patient caller got broken JSON.
            wait = _paused_until.get(model.name, 0) - time.monotonic()
            if wait > 0:
                if not model.can_see or wait > patience:
                    break
                patience -= wait
                time.sleep(wait)
            _check_daily_limit(user_id)
            started = time.monotonic()
            usage: dict[str, int] = {}
            outcome = "ok"
            try:
                return call(model, usage), model.name
            except _CallFailed as failure:
                outcome = failure.outcome
            except httpx2.TimeoutException:
                outcome = "timeout"
            except httpx2.HTTPError:
                outcome = "connection"
            except (ValidationError, ValueError, LookupError, TypeError, AttributeError):
                outcome = "invalid_answer"
            finally:
                _record(user_id, task, model.name, outcome, usage, time.monotonic() - started)
            logger.warning("AI call to %s failed: %s", model.name, outcome)
            if not may_try_next():
                raise _unavailable(models)
            may_repeat = is_patient and model.can_see and outcome in BROKEN_JSON
            if outcome != "quota" and not may_repeat:
                failures += 1
                break
    raise _unavailable(models)


def _request(model: Model, instructions: str, content: str | list[dict]) -> dict:
    return {
        "model": model.name,
        "messages": [
            {"role": "system", "content": instructions},
            {"role": "user", "content": content},
        ],
        "max_completion_tokens": 1000,
        "temperature": 0.2,
        **model.options,
    }


def _headers() -> dict[str, str]:
    return {"Authorization": f"Bearer {get_ai_settings().groq_api_key.get_secret_value()}"}


def _rejected_answer(response: httpx2.Response) -> str | None:
    """Groq refuses an answer with broken JSON, but sends it along. Often only a bracket at the
    start or end is missing, and then the answer is still good.
    """
    if response.status_code != 400:
        return None
    try:
        text = response.json()["error"]["failed_generation"].strip()
    except (ValueError, LookupError, TypeError, AttributeError):
        return None
    if text.startswith('"'):
        text = "{" + text
    return text if text.endswith("}") else text + "}"


def _check_status(model: Model, response: httpx2.Response) -> None:
    if response.status_code == 429:
        _paused_until[model.name] = time.monotonic() + _seconds_to_wait(response)
        raise _CallFailed("quota")
    if response.status_code != 200:
        raise _CallFailed(f"http_{response.status_code}")


def new_client() -> httpx2.Client:
    """Tests replace this, so they never use the real service."""
    return httpx2.Client(timeout=TIMEOUT)


def _check_daily_limit(user_id: UUID) -> None:
    with owner_session(user_id) as db:
        count = db.scalar(
            select(func.count())
            .select_from(AiCall)
            .where(
                AiCall.owner_id == user_id,
                AiCall.created_at > func.now() - timedelta(days=1),
                AiCall.outcome != "quota",  # Refused at once, so it did not use anything.
            )
        )
    limit = DEMO_CALLS_PER_DAY if get_demo_settings().demo_mode else CALLS_PER_DAY
    if count >= limit:
        raise AppError(
            429,
            "DAILY_LIMIT",
            "You have used all AI requests for today. Everything that was saved still opens.",
        )


def _record(
    user_id: UUID, task: str, model: str, outcome: str, usage: dict[str, int], seconds: float
) -> None:
    with owner_session(user_id) as db:
        db.add(
            AiCall(
                owner_id=user_id,
                task=task,
                model=model,
                outcome=outcome,
                prompt_tokens=usage.get("prompt_tokens", 0),
                answer_tokens=usage.get("completion_tokens", 0),
                milliseconds=round(seconds * 1000),
            )
        )


def _seconds_to_wait(response: httpx2.Response) -> float:
    try:
        seconds = float(response.headers["retry-after"])
    except (KeyError, ValueError):
        return DEFAULT_PAUSE
    return seconds if 0 < seconds < 100_000 else DEFAULT_PAUSE


def _unavailable(models: tuple[Model, ...]) -> AppError:
    now = time.monotonic()
    waits = [_paused_until.get(model.name, 0) - now for model in models]
    if min(waits) > 0:
        return AppError(
            429,
            "AI_QUOTA_USED",
            f"The free AI quota is used up for now. Please try again {_in_words(min(waits))}.",
            retry_after=math.ceil(min(waits)),
        )
    if waits[0] > 0:
        message = f"The AI service is busy. Please try again {_in_words(waits[0])}."
        return AppError(503, "AI_UNAVAILABLE", message)
    return AppError(503, "AI_UNAVAILABLE", "The AI service did not answer. Please try again.")


def _in_words(seconds: float) -> str:
    minutes = math.ceil(seconds / 60)
    if minutes > 90:
        return f"in about {round(minutes / 60)} hours"
    return "in a minute" if minutes <= 1 else f"in {minutes} minutes"
