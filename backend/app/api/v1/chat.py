"""Conversations about a paper."""

import json
from collections.abc import AsyncIterator
from uuid import UUID

import anyio
from fastapi import APIRouter, status
from fastapi.concurrency import iterate_in_threadpool, run_in_threadpool
from fastapi.responses import StreamingResponse

from app.api.dependencies import SignedInUser
from app.chat import service
from app.chat.schemas import (
    AskRequest,
    ConversationDetails,
    ConversationListResponse,
    ConversationResponse,
    TurnResponse,
)

router = APIRouter(tags=["chat"])


@router.get("/papers/{paper_id}/conversations")
def list_conversations(user: SignedInUser, paper_id: UUID) -> ConversationListResponse:
    conversations = service.list_conversations(user.id, paper_id)
    return ConversationListResponse(
        items=[ConversationResponse.model_validate(c) for c in conversations]
    )


@router.get("/conversations/{conversation_id}")
def get_conversation(user: SignedInUser, conversation_id: UUID) -> ConversationDetails:
    conversation, turns = service.get_conversation(user.id, conversation_id)
    return ConversationDetails(
        id=conversation.id,
        title=conversation.title,
        updated_at=conversation.updated_at,
        turns=[TurnResponse.model_validate(turn) for turn in turns],
    )


@router.delete("/conversations/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_conversation(user: SignedInUser, conversation_id: UUID) -> None:
    service.delete_conversation(user.id, conversation_id)


@router.post("/papers/{paper_id}/questions", response_class=StreamingResponse)
def ask(user: SignedInUser, paper_id: UUID, request: AskRequest) -> StreamingResponse:
    """Answers with "server-sent events": lines like `data: {"type": "text", "text": "..."}`.

    The types are "accepted", "stage", "text" and "done". To stop, close the connection.
    """
    job = service.accept(user.id, paper_id, request)
    return StreamingResponse(
        _send(job),
        media_type="text/event-stream",
        # "no-transform" stops the web server from collecting the text to compress it.
        headers={"Cache-Control": "no-cache, no-transform", "X-Accel-Buffering": "no"},
    )


async def _send(job: service.Job) -> AsyncIterator[str]:
    events = service.answer(job)
    try:
        async for event in iterate_in_threadpool(events):
            if "turn" in event:
                turn = TurnResponse.model_validate(event["turn"])
                event = event | {"turn": turn.model_dump(mode="json")}
            yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
    finally:
        # Also when the browser has gone. Then the part that was written must still be saved.
        job.stop.set()
        with anyio.CancelScope(shield=True):
            await run_in_threadpool(events.close)
