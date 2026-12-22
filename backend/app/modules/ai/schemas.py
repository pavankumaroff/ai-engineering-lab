from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, Field, StringConstraints, model_validator

MessageText = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1),
]


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: MessageText


class ChatRequest(BaseModel):
    messages: list[ChatMessage] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_conversation(self):
        for index, message in enumerate(self.messages):
            expected_role = "user" if index % 2 == 0 else "assistant"

            if message.role != expected_role:
                raise ValueError(
                    f"Message {index + 1} must have role '{expected_role}'"
                )

        if self.messages[-1].role != "user":
            raise ValueError("The final message must be the user's new prompt")

        return self


class ConversationResponse(BaseModel):
    id: UUID


class ConversationMessageRequest(BaseModel):
    message: MessageText
