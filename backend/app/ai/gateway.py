"""The only place that talks to an AI provider.

It checks the user's consent and daily limit, uses only the models listed here (all on
Groq's free plan) and records every call. There is no paid fallback: when the free quota
is used up, the user sees a message instead.
"""

import logging
import math
import time
from dataclasses import dataclass, field
from datetime import timedelta
from typing import TypeVar
from uuid import UUID

import httpx2
from pydantic import BaseModel, ValidationError
from sqlalchemy import func, select

from app.accounts.service import has_ai_consent
from app.ai.models import AiCall
from app.core.config import get_ai_settings
from app.core.errors import AppError
from app.infrastructure.database import owner_session

logger = logging.getLogger(__name__)
Answer = TypeVar("Answer", bound=BaseModel)

URL = "https://api.groq.com/openai/v1/chat/completions"
CALLS_PER_DAY = 60  # Per user. The free plan allows 100 per model for the whole app.
TIMEOUT = 10
DEFAULT_PAUSE = 60  # Seconds, when the provider does not say how long to wait.


@dataclass(frozen=True)
class Model:
    name: str
    options: dict = field(default_factory=dict)


# The second model is only used when the first one fails.
MODELS = (
    Model("qwen/qwen3.8-27b"),
    # Without "low", this model can use its whole answer budget on thinking (see POC-03).
    Model("openai/gpt-oss-20b", {"reasoning_effort": "low"}),
)

_paused_until: dict[str, float] = {}  # Models whose free quota is used up for now.


class _CallFailed(Exception):
    def __init__(self, outcome: str):
        super().__init__(outcome)
        self.outcome = outcome


def ask(
    user_id: UUID, task: str, instructions: str, content: str, answer_type: type[Answer]
) -> tuple[Answer, str]:
    """Ask for a JSON answer. Returns the checked answer and the name of the model."""
    if not get_ai_settings().groq_api_key:
        raise AppError(503, "AI_NOT_SET_UP", "AI explanations are not set up on this server.")
    if not has_ai_consent(user_id):
        raise AppError(
            403,
            "CONSENT_REQUIRED",
            "Explanations send short passages of your paper to an external AI service. "
            "You can allow this in Settings.",
        )
    for model in MODELS:
        if _paused_until.get(model.name, 0) > time.monotonic():
            continue
        _check_daily_limit(user_id)
        started = time.monotonic()
        usage: dict[str, int] = {}
        outcome = "ok"
        try:
            return _call(model, instructions, content, answer_type, usage), model.name
        except _CallFailed as failure:
            outcome = failure.outcome
            logger.warning("AI call to %s failed: %s", model.name, outcome)
        finally:
            _record(user_id, task, model.name, outcome, usage, time.monotonic() - started)
    raise _unavailable()


def _call(
    model: Model,
    instructions: str,
    content: str,
    answer_type: type[Answer],
    usage: dict[str, int],
) -> Answer:
    request = {
        "model": model.name,
        "messages": [
            {"role": "system", "content": instructions},
            {"role": "user", "content": content},
        ],
        "response_format": {"type": "json_object"},
        "max_completion_tokens": 1000,
        "temperature": 0.2,
        **model.options,
    }
    key = get_ai_settings().groq_api_key.get_secret_value()
    try:
        with new_client() as client:
            response = client.post(URL, json=request, headers={"Authorization": f"Bearer {key}"})
    except httpx2.TimeoutException:
        raise _CallFailed("timeout") from None
    except httpx2.HTTPError:
        raise _CallFailed("connection") from None

    if response.status_code == 429:
        _paused_until[model.name] = time.monotonic() + _seconds_to_wait(response)
        raise _CallFailed("quota")
    if response.status_code != 200:
        raise _CallFailed(f"http_{response.status_code}")
    try:
        body = response.json()
        usage.update(body.get("usage") or {})
        return answer_type.model_validate_json(body["choices"][0]["message"]["content"])
    except (ValidationError, ValueError, LookupError, TypeError, AttributeError):
        raise _CallFailed("invalid_answer") from None


def new_client() -> httpx2.Client:
    """Tests replace this, so they never use the real service."""
    return httpx2.Client(timeout=TIMEOUT)


def _check_daily_limit(user_id: UUID) -> None:
    with owner_session(user_id) as db:
        count = db.scalar(
            select(func.count())
            .select_from(AiCall)
            .where(AiCall.owner_id == user_id, AiCall.created_at > func.now() - timedelta(days=1))
        )
    if count >= CALLS_PER_DAY:
        raise AppError(
            429,
            "DAILY_LIMIT",
            "You have used all AI requests for today. Saved explanations still open.",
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


def _unavailable() -> AppError:
    now = time.monotonic()
    waits = [_paused_until.get(model.name, 0) - now for model in MODELS]
    if min(waits) > 0:
        return AppError(
            429,
            "AI_QUOTA_USED",
            "The free AI quota is used up for now. Please try again later.",
            retry_after=math.ceil(min(waits)),
        )
    return AppError(503, "AI_UNAVAILABLE", "The AI service did not answer. Please try again.")
