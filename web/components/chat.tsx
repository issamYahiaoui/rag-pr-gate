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
    <div className="grid h-dvh grid-cols-1 md:grid-cols-[1fr_24rem]">
      <main className="flex min-h-0 flex-col">
        <header className="space-y-2 border-b border-border px-4 py-4 sm:px-6">
          <h1 className="text-lg font-semibold">🚧 Gatekeeper</h1>
          <SiteNav current="/" />
          <p className="text-sm text-muted-foreground">
            Ask the httpx docs. Every answer cites the passage it came from. This runs live on the
            project&apos;s API: real hybrid retrieval, with the offline extractive answerer instead of an LLM,
            so no tokens are spent. Nothing you type is stored.
          </p>
        </header>
        <section className="flex-1 space-y-4 overflow-y-auto px-4 py-6 sm:px-6" aria-live="polite">
          {messages.map((message) =>
            message.role === "user" ? (
              <p key={message.id} className="ml-auto w-fit max-w-[80%] rounded-lg bg-muted px-3 py-2">
                {textOf(message)}
              </p>
            ) : (
              <AssistantMessage key={message.id} message={message} onCite={setOpen} />
            ),
          )}
          {error ? (
            <p role="alert" className="text-sm text-red-700 dark:text-red-400">
              {describeError(error)}
            </p>
          ) : null}
        </section>
        <div className="flex flex-wrap items-center gap-2 border-t border-border px-4 pt-3 sm:px-6">
          <span className="text-xs text-muted-foreground">Try:</span>
          {PRESETS.map((q) => (
            <Button key={q} variant="outline" size="sm" disabled={busy} onClick={() => ask(q)}>
              {q}
            </Button>
          ))}
        </div>
        <form
          className="flex gap-2 px-4 pt-2 pb-4 sm:px-6"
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
          <Button type="submit" disabled={busy || !input.trim()} aria-label="Send">
            <Send className="h-4 w-4" />
          </Button>
        </form>
      </main>
      <div className={open ? "fixed inset-0 z-10 min-h-0 md:static" : "hidden min-h-0 md:block"}>
        {open ? (
          <SourcePanel key={open.chunk_id} passage={open} onClose={() => setOpen(null)} />
        ) : (
          <div className="flex h-full items-center justify-center border-l border-border p-6 text-center text-sm text-muted-foreground">
            Click a citation to open its source passage.
          </div>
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
        <p className="flex items-center gap-1 text-xs text-muted-foreground">
          <Search className="h-3 w-3" /> Searched {passages.length} passages
        </p>
      ) : null}
      {text ? <AnswerText text={text} passages={passages} onCite={onCite} /> : null}
      {passages.length > 0 ? (
        <ol className="space-y-1 text-xs text-muted-foreground">
          {passages.map((p) => (
            <li key={p.chunk_id}>
              <button type="button" className="hover:underline" onClick={() => onCite(p)}>
                [{p.n}] {p.doc_id} · {p.heading}
              </button>
            </li>
          ))}
        </ol>
      ) : null}
    </Card>
  );
}
