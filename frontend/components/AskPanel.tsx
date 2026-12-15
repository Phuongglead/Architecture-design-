"use client";

import { useEffect, useRef, useState } from "react";
import { streamChat } from "@/lib/api";
import { Icon } from "@/components/Icon";
import { Lumen } from "@/components/Lumen";

interface Msg {
  role: "user" | "lumen";
  text: string;
  sources?: string[];
}

export function AskPanel({
  chapterId,
  slideIndex,
  onClose,
}: {
  chapterId: number;
  slideIndex: number;
  onClose: () => void;
}) {
  const [sessionId] = useState(() => crypto.randomUUID());
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [input, setInput] = useState("");
  const [streaming, setStreaming] = useState(false);
  const cancelRef = useRef<(() => void) | null>(null);
  const scrollRef = useRef<HTMLDivElement>(null);

  useEffect(() => () => cancelRef.current?.(), []);
  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight });
  }, [msgs]);

  function patchLast(fn: (m: Msg) => Msg) {
    setMsgs((prev) => prev.map((m, i) => (i === prev.length - 1 ? fn(m) : m)));
  }

  function ask() {
    const q = input.trim();
    if (!q || streaming) return;
    setInput("");
    setMsgs((p) => [...p, { role: "user", text: q }, { role: "lumen", text: "", sources: [] }]);
    setStreaming(true);
    cancelRef.current = streamChat(
      { chapter_id: chapterId, session_id: sessionId, slide_index: slideIndex, question: q },
      {
        onSources: (s) => patchLast((m) => ({ ...m, sources: s })),
        onDelta: (t) => patchLast((m) => ({ ...m, text: m.text + t })),
        onError: (e) => {
          patchLast((m) => ({ ...m, text: m.text || e }));
          setStreaming(false);
        },
        onDone: () => setStreaming(false),
      }
    );
  }

  const last = msgs[msgs.length - 1];
  const lumenState = streaming ? (last?.role === "lumen" && last.text ? "speaking" : "thinking") : "idle";

  return (
    <aside className="ask">
      <header className="ask-head">
        <div className="row" style={{ gap: 10 }}>
          <Lumen size={32} state={lumenState} />
          <div className="col">
            <b style={{ fontSize: 14 }}>Ask Lumen</b>
            <span className="dim" style={{ fontSize: 11 }}>Answers grounded in this chapter</span>
          </div>
        </div>
        <button className="btn btn-icon btn-ghost" onClick={onClose} aria-label="Close">
          <Icon name="x" size={18} />
        </button>
      </header>

      <div className="ask-body" ref={scrollRef}>
        {msgs.length === 0 && (
          <div className="ask-hint">
            <Lumen size={64} state="idle" />
            <p className="muted">Ask anything about this chapter. I’ll answer using only the lecture’s materials and cite where it came from.</p>
          </div>
        )}
        {msgs.map((m, i) =>
          m.role === "user" ? (
            <div key={i} className="bubble-row user">
              <div className="bubble user">{m.text}</div>
            </div>
          ) : (
            <div key={i} className="bubble-row agent">
              <div className="bubble agent">
                {m.sources && m.sources.length > 0 && (
                  <div className="cites">
                    {m.sources.map((s, j) => (
                      <span key={j} className="cite">{s}</span>
                    ))}
                  </div>
                )}
                {m.text ? <span>{m.text}</span> : <span className="dim">Thinking…</span>}
              </div>
            </div>
          )
        )}
      </div>

      <form
        className="ask-foot"
        onSubmit={(e) => {
          e.preventDefault();
          ask();
        }}
      >
        <input
          className="input"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Ask a question…"
          disabled={streaming}
          autoFocus
        />
        <button className="btn btn-primary btn-icon" type="submit" disabled={streaming || !input.trim()} aria-label="Send">
          <Icon name="send" size={16} />
        </button>
      </form>
    </aside>
  );
}
