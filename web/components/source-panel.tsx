"use client";

import { X } from "lucide-react";
import { useEffect, useState } from "react";

import { CodeBlock } from "@/components/ink/blocks";
import { Button } from "@/components/ui/button";
import { type Passage, type SourcePassage, fetchPassage, sourceUrl } from "@/lib/api";

/** The source passage a citation points at, loaded by chunk id. Mount with `key={chunk_id}`. */
export function SourcePanel({ passage, onClose }: { passage: Passage; onClose: () => void }) {
  const [source, setSource] = useState<SourcePassage | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    fetchPassage(passage.chunk_id, { signal: controller.signal })
      .then(setSource)
      .catch((e: unknown) => {
        if (!controller.signal.aborted) setError(e instanceof Error ? e.message : String(e));
      });
    return () => controller.abort();
  }, [passage.chunk_id]);

  const link = sourceUrl(passage.doc_id);
  const text = source ? source.text : passage.text;
  return (
    <aside aria-label="Source passage" className="source stack">
      <div className="flex items-start justify-between gap-4">
        <div className="section-head">
          <p className="meta">Source [{passage.n}]</p>
          <h2 className="source-title">{passage.heading || passage.doc_id}</h2>
        </div>
        <Button variant="ghost" size="icon" className="icon-edge" onClick={onClose} aria-label="Close source">
          <X className="h-5 w-5" />
        </Button>
      </div>
      {error ? (
        <p role="alert" className="out error">
          Could not load the passage: {error}
        </p>
      ) : null}
      <CodeBlock
        title={
          link ? (
            <a href={link} target="_blank" rel="noreferrer">
              {passage.doc_id}
            </a>
          ) : (
            passage.doc_id
          )
        }
        code={text}
        wrap
      />
      {source ? (
        <p className="meta">
          Characters {source.start}–{source.end} of the document.
        </p>
      ) : null}
    </aside>
  );
}
