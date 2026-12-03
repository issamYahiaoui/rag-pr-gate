"use client";

import { useChat } from "@ai-sdk/react";
import { DefaultChatTransport, type UIMessage } from "ai";
import { Search, Send } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { AnswerText } from "@/components/answer";
import { SiteNav } from "@/components/site-nav";
import { SourcePanel } from "@/components/source-panel";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import {
  CHAT_URL,
  MAX_QUESTION_CHARS,
  PRESETS,
  type Passage,
  SEARCH_TOOL,
  describeError,
  initialQuestion,
  parsePassages,
} from "@/lib/api";

function passagesOf(message: UIMessage): Passage[] {
  for (const part of message.parts) {
    if (part.type === `tool-${SEARCH_TOOL}` && "state" in part && part.state === "output-available") {
      return parsePassages(part.output);
    }
  }
  return [];
}

function textOf(message: UIMessage): string {
  return message.parts.map((p) => (p.type === "text" ? p.text : "")).join("");
}

export function Chat() {
  const { messages, sendMessage, status, error } = useChat({
    transport: new DefaultChatTransport({ api: CHAT_URL }),
  });
  const [input, setInput] = useState("");
  const [open, setOpen] = useState<Passage | null>(null);
  const busy = status === "submitted" || status === "streaming";

  const ask = (text: string) => {
    if (!text.trim() || busy) return;
    void sendMessage({ text: text.trim() });
    setInput("");
  };

  // Open with a working example: ask once on first load. A question passed as `#q=` is read
  // from the fragment, which browsers never send to a server, so it is not logged anywhere.
  const asked = useRef(false);
  useEffect(() => {
    if (asked.current) return;
    asked.current = true;
    const q = new URLSearchParams(window.location.hash.slice(1)).get("q") ?? undefined;
    void sendMessage({ text: initialQuestion(q) });
  }, [sendMessage]);

  return (
    <div className="wrap chat">
      <main id="main" className="chat-main">
        <div className="section">
          <SiteNav current="/" />
          <div className="section-head">
            <h1>Ask the httpx docs</h1>
            <p className="muted">
              Every answer cites the passage it came from. This runs live on the project&apos;s API: real
              hybrid retrieval, with the offline extractive answerer instead of an LLM, so no tokens are
              spent. Nothing you type is stored.
            </p>
          </div>
        </div>
        <section className="chat-log" aria-label="Conversation" aria-live="polite">
          {messages.map((message) =>
            message.role === "user" ? (
              <p key={message.id} className="ml-auto w-fit max-w-[80%] rounded-2xl bg-fill-2 px-4 py-2">
                {textOf(message)}
              </p>
            ) : (
              <AssistantMessage key={message.id} message={message} onCite={setOpen} />
            ),
          )}
          {error ? (
            <p role="alert" className="out error">
              Error: {describeError(error)}
            </p>
          ) : null}
        </section>
        <div className="stack">
          <div className="chips items-center">
            <span className="meta">Try:</span>
            {PRESETS.map((q) => (
              <button
                key={q}
                type="button"
                className="chip disabled:cursor-not-allowed disabled:opacity-45"
                disabled={busy}
                onClick={() => ask(q)}
              >
                {q}
              </button>
            ))}
          </div>
          <form
            className="flex gap-2"
            onSubmit={(e) => {
              e.preventDefault();
              ask(input);
            }}
          >
            <Input
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Ask a question about httpx"
              aria-label="Question"
              maxLength={MAX_QUESTION_CHARS}
            />
            <Button type="submit" size="icon" disabled={busy || !input.trim()} aria-label="Send">
              <Send className="h-5 w-5" />
            </Button>
          </form>
        </div>
      </main>
      <div className={open ? "chat-side open" : "chat-side"}>
        {open ? (
          <SourcePanel key={open.chunk_id} passage={open} onClose={() => setOpen(null)} />
        ) : (
          <p className="note">Click a citation to open its source passage.</p>
        )}
      </div>
    </div>
  );
}

function AssistantMessage({ message, onCite }: { message: UIMessage; onCite: (p: Passage) => void }) {
  const passages = passagesOf(message);
  const text = textOf(message);
  return (
    <Card className="space-y-3">
      {passages.length > 0 ? (
        <p className="meta flex items-center gap-2">
          <Search className="h-4 w-4" aria-hidden /> Searched {passages.length} passages
        </p>
      ) : null}
      {text ? <AnswerText text={text} passages={passages} onCite={onCite} /> : null}
      {passages.length > 0 ? (
        <ol className="meta grid gap-1 p-0" role="list">
          {passages.map((p) => (
            <li key={p.chunk_id}>
              <button type="button" className="text-start hover:underline" onClick={() => onCite(p)}>
                [{p.n}] {p.doc_id} · {p.heading}
              </button>
            </li>
          ))}
        </ol>
      ) : null}
    </Card>
  );
}
