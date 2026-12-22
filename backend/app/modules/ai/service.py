import asyncio
import logging
from collections.abc import AsyncGenerator

import anyio
from google import genai
from google.genai import types

from app.core.config import settings
from app.modules.ai.schemas import ChatMessage

logger = logging.getLogger(__name__)

MAX_INPUT_TOKENS = 1500


class InputTokenLimitError(Exception):
    pass


class AIService:
    def __init__(self):
        self.client = genai.Client(api_key=settings.GEMINI_API_KEY)
        self.model = settings.GEMINI_MODEL

    def build_contents(
        self,
        messages: list[ChatMessage],
    ) -> list[types.Content]:
        return [
            types.Content(
                role="model" if message.role == "assistant" else "user",
                parts=[types.Part.from_text(text=message.content)],
            )
            for message in messages
        ]

    async def count_tokens(
        self,
        contents: list[types.Content],
    ) -> int:
        response = await self.client.aio.models.count_tokens(
            model=self.model,
            contents=contents,
        )

        if response.total_tokens is None:
            raise ValueError("Unable to determine input token count")

        return response.total_tokens

    async def trim_history(
        self,
        messages: list[ChatMessage],
    ) -> tuple[list[types.Content], int]:

        contents = self.build_contents(messages)

        while True:
            input_tokens = await self.count_tokens(contents)

            print("\n========== TOKEN CHECK ==========")
            print(f"Total messages: {len(contents)}")
            print(f"Input tokens: {input_tokens}")
            print(f"Maximum allowed: {MAX_INPUT_TOKENS}")
            print("=================================\n")

            # Input fits within our token budget.
            if input_tokens <= MAX_INPUT_TOKENS:
                return contents, input_tokens

            # Only the current user message remains.
            if len(contents) == 1:
                raise InputTokenLimitError(
                    f"Your message exceeds the maximum input "
                    f"limit of {MAX_INPUT_TOKENS} tokens. "
                    "Please shorten your message."
                )

            # Remove the oldest user-assistant pair.
            contents = contents[2:]

            print("Removed oldest conversation turn")

    async def generate_chat_stream(
        self,
        messages: list[ChatMessage],
    ) -> AsyncGenerator[str, None]:

        stream = None
        usage_metadata = None

        try:
            logger.info("Gemini generation started")

            contents, input_tokens = await self.trim_history(messages)

            print("\n========== BEFORE GENERATION ==========")
            print(f"Model: {self.model}")
            print(f"Original messages: {len(messages)}")
            print(f"Selected messages: {len(contents)}")
            print(f"Input tokens: {input_tokens}")
            print("=======================================\n")

            stream = await self.client.aio.models.generate_content_stream(
                model=self.model,
                contents=contents,
            )

            async for chunk in stream:

                # Capture the latest available usage metadata.
                if chunk.usage_metadata is not None:
                    usage_metadata = chunk.usage_metadata

                if chunk.text:
                    yield chunk.text

            # Display token usage after generation.
            if usage_metadata is not None:
                print("\n========== AFTER GENERATION ==========")

                print(f"Input tokens: " f"{usage_metadata.prompt_token_count}")

                print(f"Output tokens: " f"{usage_metadata.candidates_token_count}")

                print(f"Thinking tokens: " f"{usage_metadata.thoughts_token_count}")

                print(f"Cached tokens: " f"{usage_metadata.cached_content_token_count}")

                print(f"Total tokens: " f"{usage_metadata.total_token_count}")

                print("======================================\n")

            logger.info("Gemini generation completed")

        except asyncio.CancelledError:
            logger.info("Gemini generation cancelled")
            raise

        finally:
            if stream is not None:
                close = getattr(stream, "aclose", None)

                if close is not None:
                    with anyio.CancelScope(shield=True):
                        await close()

                    logger.info("Gemini stream closed")


ai_service = AIService()
