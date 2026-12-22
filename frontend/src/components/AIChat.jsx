import { useState, useEffect, useRef } from "react";
import {
  createConversation,
  getConversationMessages,
  streamAIResponse,
} from "../services/aiService";

function AIChat() {
  const [message, setMessage] = useState("");
  const [messages, setMessages] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const [conversationId, setConversationId] = useState(
    () => localStorage.getItem("conversationId"),
  );

  const [historyLoading, setHistoryLoading] = useState(
    Boolean(conversationId),
  );

  const [historyError, setHistoryError] = useState(false);

  const messagesEndRef = useRef(null);
  const abortControllerRef = useRef(null);

  // Restore conversation history when the page loads.
  useEffect(() => {
    const savedConversationId = localStorage.getItem("conversationId");

    if (!savedConversationId) return;

    const controller = new AbortController();

    async function loadHistory() {
      try {
        const history = await getConversationMessages(
          savedConversationId,
          controller.signal,
        );

        if (controller.signal.aborted) return;

        const formattedMessages = history.map((item) => ({
          id: crypto.randomUUID(),
          role: item.role,
          content: item.content,
        }));

        setMessages(formattedMessages);
      } catch (error) {
        if (controller.signal.aborted) return;

        setError(error.message);
        setHistoryError(true);
      } finally {
        if (!controller.signal.aborted) {
          setHistoryLoading(false);
        }
      }
    }

    loadHistory();

    return () => {
      controller.abort();
    };
  }, []);

  // Automatically scroll when new chunks arrive.
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({
      behavior: "instant",
    });
  }, [messages, loading, error]);

  // Cancel generation when the component unmounts.
  useEffect(() => {
    return () => {
      abortControllerRef.current?.abort();
    };
  }, []);

  async function handleSubmit(e) {
    e.preventDefault();

    const prompt = message.trim();

    if (
      !prompt ||
      loading ||
      historyLoading ||
      historyError ||
      abortControllerRef.current
    ) {
      return;
    }

    const controller = new AbortController();
    abortControllerRef.current = controller;

    setLoading(true);
    setError("");

    try {
      let currentConversationId = conversationId;

      // Create a conversation only for the first message.
      if (!currentConversationId) {
        const conversation = await createConversation(
          controller.signal,
        );

        if (controller.signal.aborted) return;

        currentConversationId = conversation.id;

        setConversationId(currentConversationId);

        localStorage.setItem(
          "conversationId",
          currentConversationId,
        );
      }

      // Create user message.
      const userMessage = {
        id: crypto.randomUUID(),
        role: "user",
        content: prompt,
      };

      // Create an empty assistant message for streaming.
      const assistantMessage = {
        id: crypto.randomUUID(),
        role: "assistant",
        content: "",
      };

      setMessages((previous) => [
        ...previous,
        userMessage,
        assistantMessage,
      ]);

      setMessage("");

      await streamAIResponse(
        currentConversationId,
        prompt,

        // Handle chunk event.
        (chunk) => {
          setMessages((previous) =>
            previous.map((item) =>
              item.id === assistantMessage.id
                ? {
                    ...item,
                    content: item.content + chunk,
                  }
                : item,
            ),
          );
        },

        // Handle done event.
        (data) => {
          console.log(data.message);
        },

        // Handle error event.
        (errorMessage) => {
          setError(errorMessage);
        },

        controller.signal,
      );

      // Remove empty assistant bubbles after cancellation or failure.
      setMessages((previous) =>
        previous.filter(
          (item) =>
            item.id !== assistantMessage.id || item.content.trim(),
        ),
      );
    } catch (error) {
      if (!controller.signal.aborted) {
        setError(error.message);
      }
    } finally {
      abortControllerRef.current = null;
      setLoading(false);
    }
  }

  // Stop the current generation.
  function handleStop() {
    abortControllerRef.current?.abort();
  }

  // Start a new conversation.
  function handleNewChat() {
    if (loading || historyLoading) return;

    localStorage.removeItem("conversationId");

    setConversationId(null);
    setMessages([]);
    setMessage("");
    setError("");
    setHistoryError(false);
  }

  // Enter to send, Shift + Enter for a new line.
  function handleKeyDown(e) {
    if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
      e.preventDefault();
      e.currentTarget.form?.requestSubmit();
    }
  }

  return (
    <section className="chat-container">
      {/* Header */}
      <header className="chat-header">
        <div className="brand-icon">✦</div>

        <div className="header-info">
          <h1>AI Streaming Chat</h1>
          <p>Powered by Google Gemini</p>
        </div>

        <button
          type="button"
          className="new-chat-button"
          onClick={handleNewChat}
          disabled={loading || historyLoading}
        >
          + New Chat
        </button>

        <div className="status">
          <span className="status-dot" />

          {historyLoading
            ? "Loading history"
            : historyError
              ? "History unavailable"
              : loading
                ? "Generating"
                : "Ready"}
        </div>
      </header>

      {/* Messages */}
      <div className="chat-messages">
        {/* Loading conversation history */}
        {historyLoading && (
          <div className="empty-state">
            <div className="empty-icon">✦</div>
            <p>Loading conversation history...</p>
          </div>
        )}

        {/* Empty conversation */}
        {!historyLoading && !historyError && messages.length === 0 && (
          <div className="empty-state">
            <div className="empty-icon">✦</div>

            <h2>How can I help you?</h2>

            <p>
              Ask a question and experience real-time AI responses
              powered by FastAPI and Google Gemini.
            </p>
          </div>
        )}

        {/* Render conversation messages */}
        {messages.map((item, index) => {
          const isGenerating =
            loading &&
            index === messages.length - 1 &&
            item.role === "assistant";

          if (item.role === "user") {
            return (
              <div key={item.id} className="message user-message">
                <div className="user-bubble">{item.content}</div>
              </div>
            );
          }

          return (
            <div key={item.id} className="message ai-message">
              <div className="ai-avatar">✦</div>

              <div className="ai-bubble">
                <div className="ai-label">GEMINI</div>

                <div className="ai-response">{item.content}</div>

                {isGenerating && (
                  <div className="typing-indicator">
                    <span />
                    <span />
                    <span />

                    <small>Generating response...</small>
                  </div>
                )}
              </div>
            </div>
          );
        })}

        {/* Error message */}
        {error && (
          <div className="error-message" role="alert">
            {error}

            {historyError && (
              <button
                type="button"
                className="new-chat-button"
                onClick={() => window.location.reload()}
              >
                Retry
              </button>
            )}
          </div>
        )}

        <div ref={messagesEndRef} />
      </div>

      {/* Input section */}
      <footer className="chat-footer">
        <form className="chat-form" onSubmit={handleSubmit}>
          <textarea
            className="chat-input"
            value={message}
            onChange={(e) => setMessage(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Ask anything..."
            aria-label="Your message"
            rows={1}
            disabled={loading || historyLoading || historyError}
          />

          {loading ? (
            <button
              className="stop-button"
              type="button"
              onClick={handleStop}
              aria-label="Stop generation"
              title="Stop generation"
            >
              <span className="stop-icon" />
            </button>
          ) : (
            <button
              className="send-button"
              type="submit"
              disabled={
                !message.trim() || historyLoading || historyError
              }
              aria-label="Send message"
            >
              <svg
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="2"
                strokeLinecap="round"
                strokeLinejoin="round"
              >
                <path d="M22 2L7 17" />
                <path d="M22 2L12 22L7 17L2 12L22 2Z" />
              </svg>
            </button>
          )}
        </form>

        <p className="footer-text">
          FastAPI · Gemini · PostgreSQL · Server-Sent Events
        </p>
      </footer>
    </section>
  );
}

export default AIChat;