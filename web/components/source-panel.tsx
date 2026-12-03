"use client";

import { X } from "lucide-react";
import { useEffect, useState } from "react";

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
  return (
    <aside
      aria-label="Source passage"
      className="flex h-full flex-col gap-3 border-l border-border bg-card p-4"
    >
      <div className="flex items-start justify-between gap-2">
        <div>
          <p className="text-xs text-muted-foreground">Source [{passage.n}]</p>
          <h2 className="font-semibold">{passage.heading || passage.doc_id}</h2>
          {link ? (
            <a
              className="text-xs text-muted-foreground underline"
              href={link}
              target="_blank"
              rel="noreferrer"
            >
              {passage.doc_id}
            </a>
          ) : (
            <p className="text-xs text-muted-foreground">{passage.doc_id}</p>
          )}
        </div>
        <Button variant="ghost" size="icon" onClick={onClose} aria-label="Close source">
          <X className="h-4 w-4" />
        </Button>
      </div>
      {error ? (
        <p role="alert" className="text-sm text-red-700 dark:text-red-400">
          {error}
        </p>
      ) : null}
      <pre className="flex-1 overflow-auto rounded-md bg-muted p-3 text-xs leading-5 whitespace-pre-wrap">
        {source ? source.text : passage.text}
      </pre>
      {source ? (
        <p className="text-xs text-muted-foreground">
          Characters {source.start}–{source.end} of the document.
        </p>
      ) : null}
    </aside>
  );
}
