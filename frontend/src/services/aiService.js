import { parseSSEEvent } from "../utils/sseParser";

const BASE_URL = import.meta.env.VITE_API_BASE_URL;

// Create a new conversation.
export async function createConversation(signal) {
  const response = await fetch(`${BASE_URL}/ai/conversations`, {
    method: "POST",
    signal,
  });

  if (!response.ok) {
    throw new Error("Failed to create conversation");
  }

  return response.json();
}

// Load previous messages from PostgreSQL.
export async function getConversationMessages(conversationId, signal) {
  const response = await fetch(
    `${BASE_URL}/ai/conversations/${encodeURIComponent(conversationId)}/messages`,
    { signal },
  );

  if (!response.ok) {
    throw new Error("Failed to load conversation history");
  }

  return response.json();
}

// Stream AI response.
export async function streamAIResponse(
  conversationId,
  message,
  onChunk,
  onDone,
  onError,
  signal,
) {
  let reader;

  try {
    const response = await fetch(
      `${BASE_URL}/ai/conversations/${encodeURIComponent(conversationId)}/stream`,
      {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Accept: "text/event-stream",
        },
        body: JSON.stringify({ message }),
        signal,
      },
    );

    if (!response.ok) {
      throw new Error(`Request failed: ${response.status}`);
    }

    if (!response.body) {
      throw new Error("Response body is unavailable");
    }

    reader = response.body.getReader();

    const decoder = new TextDecoder();

    let buffer = "";

    while (true) {
      const { value, done } = await reader.read();

      if (done) {
        throw new Error("Stream ended before generation completed");
      }

      buffer += decoder.decode(value, {
        stream: true,
      });

      const events = buffer.split(/\r?\n\r?\n/);

      buffer = events.pop() ?? "";

      for (const rawEvent of events) {
        if (!rawEvent.trim()) continue;

        const parsed = parseSSEEvent(rawEvent);

        if (!parsed) continue;

        if (parsed.event === "chunk") {
          onChunk(parsed.data.text);
        } else if (parsed.event === "done") {
          onDone(parsed.data);
          return;
        } else if (parsed.event === "error") {
          throw new Error(parsed.data.message);
        }
      }
    }
  } catch (error) {
    if (signal?.aborted || error.name === "AbortError") {
      console.log("Generation cancelled by user");
      return;
    }

    onError(error.message);
  } finally {
    if (reader) {
      try {
        await reader.cancel();
      } catch {
        // Stream may already be closed.
      } finally {
        reader.releaseLock();
      }
    }
  }
}