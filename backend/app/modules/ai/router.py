from uuid import UUID

import asyncio
import logging
from contextlib import aclosing

import anyio
from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

from app.core.stream import format_sse
from app.modules.ai.conversation_service import (
    ConversationChangedError,
    load_history,
    save_exchange,
)
from app.modules.ai.schemas import (
    ChatRequest,
    ConversationResponse,
    ChatMessage,
    ConversationMessageRequest,
)
from app.modules.ai.service import ai_service, InputTokenLimitError

from app.core.database import SessionFactory
from app.modules.ai.models import Conversation

MAX_HISTORY_TURNS = 3

router = APIRouter(prefix="/ai", tags=["AI"])

logger = logging.getLogger(__name__)


class ManagedStreamingResponse(StreamingResponse):

    async def __call__(self, scope, receive, send):
        try:
            await super().__call__(scope, receive, send)

        finally:
            close = getattr(self.body_iterator, "aclose", None)

            if close is not None:
                with anyio.CancelScope(shield=True):
                    await close()


@router.post("/chat/stream")
async def chat_stream(request: ChatRequest):

    async def event_generator():

        try:
            async with aclosing(
                ai_service.generate_chat_stream(request.messages)
            ) as stream:

                async for chunk in stream:
                    yield format_sse("chunk", {"text": chunk})

            yield format_sse("done", {"message": "Generation completed"})

        except asyncio.CancelledError:
            logger.info("Client streaming task cancelled")
            raise

        except Exception:
            logger.exception("AI streaming failed")

            yield format_sse("error", {"message": "AI generation failed"})

        finally:
            logger.info("SSE generator closed")

    return ManagedStreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/conversations", response_model=ConversationResponse, status_code=201)
async def create_conversation() -> ConversationResponse:
    async with SessionFactory.begin() as session:
        conversation = Conversation()
        session.add(conversation)
        await session.flush()

    return ConversationResponse(id=conversation.id)


@router.get(
    "/conversations/{conversation_id}/messages",
    response_model=list[ChatMessage],
)
async def get_conversation_messages(conversation_id: UUID):
    result = await load_history(conversation_id)

    if result is None:
        raise HTTPException(status_code=404, detail="Conversation not found")

    history, _ = result
    return history


@router.post("/conversations/{conversation_id}/stream")
async def stream_conversation_message(
    conversation_id: UUID,
    request: ConversationMessageRequest,
):
    result = await load_history(conversation_id, max_turns=MAX_HISTORY_TURNS)

    if result is None:
        raise HTTPException(status_code=404, detail="Conversation not found")

    history, last_message_id = result
    messages = [*history, ChatMessage(role="user", content=request.message)]

    async def event_generator():
        reply_parts: list[str] = []

        try:
            async with aclosing(ai_service.generate_chat_stream(messages)) as stream:
                async for chunk in stream:
                    reply_parts.append(chunk)
                    yield format_sse("chunk", {"text": chunk})

            reply = "".join(reply_parts)

            if not reply.strip():
                yield format_sse("error", {"message": "Gemini returned an empty reply"})
                return

            await save_exchange(
                conversation_id=conversation_id,
                expected_last_message_id=last_message_id,
                prompt=request.message,
                reply=reply,
            )

            yield format_sse("done", {"message": "Generation completed"})

        except asyncio.CancelledError:
            logger.info("Conversation stream cancelled")
            raise

        except InputTokenLimitError as error:
            yield format_sse("error", {"message": str(error)})

        except ConversationChangedError as error:
            yield format_sse("error", {"message": str(error)})

        except Exception:
            logger.exception("Conversation stream failed")
            yield format_sse("error", {"message": "Could not complete the exchange"})

    return ManagedStreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )
