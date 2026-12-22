from uuid import UUID

from sqlalchemy import func, select

from app.core.database import SessionFactory
from app.modules.ai.models import ChatMessageRow, Conversation
from app.modules.ai.schemas import ChatMessage


class ConversationChangedError(Exception):
    pass


async def load_history(
    conversation_id: UUID,
    *,
    max_turns: int | None = None,
) -> tuple[list[ChatMessage], int | None] | None:

    if max_turns is not None and max_turns < 1:
        raise ValueError("max_turns must be positive")

    async with SessionFactory() as session:
        conversation = await session.get(Conversation, conversation_id)

        if conversation is None:
            return None

        statement = select(ChatMessageRow).where(
            ChatMessageRow.conversation_id == conversation_id
        )

        if max_turns is None:
            statement = statement.order_by(ChatMessageRow.id)

        else:
            statement = statement.order_by(ChatMessageRow.id.desc()).limit(
                2 * max_turns
            )

        rows = list((await session.scalars(statement)).all())

        if max_turns is not None:
            rows.reverse()

        history = [ChatMessage(role=row.role, content=row.content) for row in rows]

        last_message_id = rows[-1].id if rows else None

        return history, last_message_id


async def save_exchange(
    conversation_id: UUID,
    expected_last_message_id: int | None,
    prompt: str,
    reply: str,
) -> None:
    async with SessionFactory.begin() as session:
        # Serialize saves for this conversation, including its first exchange.
        conversation = await session.get(
            Conversation, conversation_id, with_for_update=True
        )

        if conversation is None:
            raise ConversationChangedError("This conversation no longer exists.")

        latest_id = await session.scalar(
            select(func.max(ChatMessageRow.id)).where(
                ChatMessageRow.conversation_id == conversation_id
            )
        )

        if latest_id != expected_last_message_id:
            raise ConversationChangedError(
                "Another reply was saved in this conversation. "
                "Reload the conversation and try again."
            )

        session.add(
            ChatMessageRow(
                conversation_id=conversation_id,
                role="user",
                content=prompt,
            )
        )
        await session.flush()

        session.add(
            ChatMessageRow(
                conversation_id=conversation_id,
                role="assistant",
                content=reply,
            )
        )
