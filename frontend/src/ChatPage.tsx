import { useCallback, useEffect, useRef, useState } from "react";
import {
  type SessionDTO,
  type SourceDTO,
  createSession,
  fetchSessions,
  fetchSessionDetail,
  deleteSession as deleteSessionApi,
  submitQuery,
} from "./api.ts";

// ---------------------------------------------------------------------------
// SSE helpers
// ---------------------------------------------------------------------------

interface SSEEvent {
  type: string;
  data: Record<string, unknown>;
}

function parseSSEBuffer(buffer: string): {
  events: SSEEvent[];
  remaining: string;
} {
  const events: SSEEvent[] = [];
  const parts = buffer.split("\n\n");
  const remaining = parts.pop() ?? "";

  for (const part of parts) {
    if (!part.trim()) continue;
    let eventType = "";
    const dataLines: string[] = [];

    for (const line of part.split("\n")) {
      if (line.startsWith("event: ")) {
        eventType = line.slice(7).trim();
      } else if (line.startsWith("data: ")) {
        dataLines.push(line.slice(6));
      }
    }

    if (eventType && dataLines.length) {
      try {
        events.push({
          type: eventType,
          data: JSON.parse(dataLines.join("\n")),
        });
      } catch {
        /* skip malformed events */
      }
    }
  }

  return { events, remaining };
}

// ---------------------------------------------------------------------------
// Types
// ---------------------------------------------------------------------------

interface ChatMessage {
  type: "query" | "response";
  id: string;
  text: string;
  sources?: SourceDTO[];
}

// ---------------------------------------------------------------------------
// Sub-components
// ---------------------------------------------------------------------------

function SourceItem({ source }: { source: SourceDTO }) {
  const [expanded, setExpanded] = useState(false);

  return (
    <div
      data-testid="source-item"
      className={`source-item ${expanded ? "expanded" : ""}`}
      onClick={() => setExpanded((v) => !v)}
    >
      <div className="source-header">
        <span data-testid="source-filename" className="source-filename">
          {source.documentFilename}
        </span>
        <span data-testid="source-score" className="source-score">
          {(source.relevanceScore * 100).toFixed(0)}%
        </span>
      </div>
      {expanded && (
        <div data-testid="source-full-text" className="source-expanded">
          {source.chunkExcerpt}
        </div>
      )}
    </div>
  );
}

function SourceList({ sources }: { sources: SourceDTO[] }) {
  return (
    <div data-testid="chat-sources" className="sources-section">
      <h4 className="sources-heading">Sources</h4>
      {sources.map((s, i) => (
        <SourceItem key={i} source={s} />
      ))}
    </div>
  );
}

// ---------------------------------------------------------------------------
// ChatPage
// ---------------------------------------------------------------------------

export function ChatPage() {
  const [sessions, setSessions] = useState<SessionDTO[]>([]);
  const [activeSessionId, setActiveSessionId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [inputText, setInputText] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [validationError, setValidationError] = useState<string | null>(null);
  const [streamingAnswer, setStreamingAnswer] = useState("");
  const [deleteTarget, setDeleteTarget] = useState<SessionDTO | null>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  // Scroll to bottom on message/streaming changes
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, streamingAnswer]);

  const loadSessions = useCallback(async () => {
    try {
      const list = await fetchSessions();
      setSessions(list);
    } catch {
      /* ignore */
    }
  }, []);

  const loadSessionMessages = useCallback(async (sessionId: string) => {
    try {
      const detail = await fetchSessionDetail(sessionId);
      const msgs: ChatMessage[] = [];
      for (const m of detail.messages) {
        if (m.type === "query") {
          msgs.push({ type: "query", id: m.id, text: m.questionText ?? "" });
        } else if (m.type === "response") {
          msgs.push({
            type: "response",
            id: m.id,
            text: m.answerText ?? "",
            sources: m.sources,
          });
        }
      }
      setMessages(msgs);
    } catch {
      /* ignore */
    }
  }, []);

  useEffect(() => {
    loadSessions();
  }, [loadSessions]);

  // ---- actions ----

  const handleSelectSession = useCallback(
    (sessionId: string) => {
      setActiveSessionId(sessionId);
      setError(null);
      setValidationError(null);
      setStreamingAnswer("");
      loadSessionMessages(sessionId);
    },
    [loadSessionMessages],
  );

  const handleNewChat = useCallback(() => {
    setActiveSessionId(null);
    setMessages([]);
    setStreamingAnswer("");
    setError(null);
    setValidationError(null);
    loadSessions();
  }, [loadSessions]);

  const handleDeleteSession = useCallback(
    async (sessionId: string) => {
      try {
        await deleteSessionApi(sessionId);
        setSessions((prev) => prev.filter((s) => s.id !== sessionId));
        if (activeSessionId === sessionId) {
          setActiveSessionId(null);
          setMessages([]);
        }
      } catch {
        /* ignore */
      }
    },
    [activeSessionId],
  );

  const handleSend = useCallback(async () => {
    if (!inputText.trim()) {
      setValidationError("Please enter a question.");
      return;
    }
    if (inputText.length > 1000) {
      setValidationError("Question must not exceed 1000 characters.");
      return;
    }

    setValidationError(null);
    setError(null);

    let sessionId = activeSessionId;
    if (!sessionId) {
      try {
        const session = await createSession();
        sessionId = session.id;
        setActiveSessionId(sessionId);
        setSessions((prev) => [session, ...prev]);
      } catch {
        setError("Failed to create session.");
        return;
      }
    }

    const question = inputText;
    setInputText("");
    setMessages((prev) => [
      ...prev,
      { type: "query", id: crypto.randomUUID(), text: question },
    ]);
    setLoading(true);
    setStreamingAnswer("");

    try {
      const response = await submitQuery(sessionId, question);

      if (!response.ok) {
        const err = await response.json();
        if (err.error === "NO_DOCUMENTS_INDEXED") {
          setError(
            "No documents have been indexed yet. Please upload documents before asking questions.",
          );
        } else {
          setError(err.message || "An error occurred.");
        }
        setMessages((prev) => prev.slice(0, -1));
        setLoading(false);
        return;
      }

      const reader = response.body!.getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      let answer = "";
      let hadComplete = false;
      let hadError = false;

      const processEvents = (events: SSEEvent[]) => {
        for (const event of events) {
          switch (event.type) {
            case "token":
              answer += (event.data as { token: string }).token;
              setStreamingAnswer(answer);
              break;
            case "complete":
              hadComplete = true;
              break;
            case "error":
              hadError = true;
              setError(
                (event.data.message as string) ||
                  "An error occurred during generation.",
              );
              break;
          }
        }
      };

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const { events, remaining } = parseSSEBuffer(buffer);
        buffer = remaining;
        processEvents(events);
      }

      if (buffer.trim()) {
        const { events } = parseSSEBuffer(buffer + "\n\n");
        processEvents(events);
      }

      if (hadComplete && sessionId) {
        setMessages((prev) => [
          ...prev,
          {
            type: "response",
            id: crypto.randomUUID(),
            text: answer,
            sources: [],
          },
        ]);
        setStreamingAnswer("");
        setLoading(false);
        await loadSessionMessages(sessionId);
        await loadSessions();
      } else if (hadError) {
        setStreamingAnswer("");
        setLoading(false);
      } else {
        setStreamingAnswer("");
        setLoading(false);
      }
    } catch {
      setError("An error occurred.");
      setStreamingAnswer("");
      setLoading(false);
    }
  }, [inputText, activeSessionId, loadSessionMessages, loadSessions]);

  // ---- render ----

  const showEmptyState =
    messages.length === 0 && !streamingAnswer && !loading && !error;

  return (
    <div className="chat-layout">
      {/* Sidebar */}
      <aside className="chat-sidebar">
        <button
          className="btn btn-primary sidebar-new-chat"
          onClick={handleNewChat}
        >
          New Chat
        </button>

        <div className="session-list">
          {sessions.map((session) => (
            <div
              key={session.id}
              data-testid="session-item"
              className={`session-item ${activeSessionId === session.id ? "active" : ""}`}
            >
              <div
                className="session-title"
                onClick={() => handleSelectSession(session.id)}
              >
                {session.title || "New Session"}
              </div>
              <button
                className="btn btn-danger session-delete-btn"
                onClick={(e) => {
                  e.stopPropagation();
                  setDeleteTarget(session);
                }}
              >
                Delete
              </button>
            </div>
          ))}
        </div>
      </aside>

      {/* Main chat area */}
      <main className="chat-main">
        <div className="chat-messages">
          {showEmptyState && (
            <div data-testid="chat-empty-state" className="chat-empty-state">
              <h2>Ask a question about your documents</h2>
              <p>Start a conversation by typing a question below.</p>
            </div>
          )}

          {validationError && (
            <div data-testid="chat-validation-error" className="error-banner">
              {validationError}
            </div>
          )}

          {error && (
            <div data-testid="chat-error" className="error-banner">
              {error}
            </div>
          )}

          {messages.map((msg) => (
            <div key={msg.id}>
              {msg.type === "query" && (
                <div
                  data-testid="chat-message-query"
                  className="chat-message chat-message-query"
                >
                  <div className="message-text">{msg.text}</div>
                </div>
              )}
              {msg.type === "response" && (
                <div
                  data-testid="chat-message-response"
                  className="chat-message chat-message-response"
                >
                  <div className="message-text">{msg.text}</div>
                  {msg.sources && msg.sources.length > 0 && (
                    <SourceList sources={msg.sources} />
                  )}
                </div>
              )}
            </div>
          ))}

          {streamingAnswer && (
            <div
              data-testid="chat-message-response"
              className="chat-message chat-message-response"
            >
              <div className="message-text">{streamingAnswer}</div>
            </div>
          )}

          {loading && (
            <div data-testid="chat-loading" className="chat-loading">
              <div className="loading-dots">
                <span />
                <span />
                <span />
              </div>
              Generating answer…
            </div>
          )}

          <div ref={messagesEndRef} />
        </div>

        {/* Input area */}
        <div className="chat-input-area">
          <input
            data-testid="chat-input"
            type="text"
            className="chat-input-field"
            placeholder="Ask a question..."
            value={inputText}
            onChange={(e) => {
              setInputText(e.target.value);
              if (validationError) setValidationError(null);
            }}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !loading) handleSend();
            }}
            disabled={loading}
          />
          <button
            className="btn btn-primary chat-send-btn"
            onClick={handleSend}
            disabled={loading}
          >
            Send
          </button>
        </div>
      </main>

      {/* Delete confirmation dialog */}
      {deleteTarget && (
        <div className="dialog-overlay">
          <div className="dialog" role="dialog" aria-modal="true">
            <h2>Delete Session</h2>
            <p>
              Are you sure you want to delete this chat session? This action
              cannot be undone.
            </p>
            <div className="dialog-actions">
              <button
                className="btn btn-secondary"
                onClick={() => setDeleteTarget(null)}
              >
                Cancel
              </button>
              <button
                className="btn btn-danger"
                onClick={() => {
                  handleDeleteSession(deleteTarget.id);
                  setDeleteTarget(null);
                }}
              >
                Confirm Delete
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
