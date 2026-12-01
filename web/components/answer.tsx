import type { Passage } from "@/lib/api";
import { splitCitations } from "@/lib/api";

/** Answer text with each `[n]` rendered as a button that opens passage n. */
export function AnswerText({
  text,
  passages,
  onCite,
}: {
  text: string;
  passages: Passage[];
  onCite: (passage: Passage) => void;
}) {
  return (
    <p className="leading-7 whitespace-pre-wrap">
      {splitCitations(text).map((segment, i) => {
        if (segment.kind === "text") return <span key={i}>{segment.text}</span>;
        const passage = passages.find((p) => p.n === segment.n);
        if (!passage) return <span key={i}>[{segment.n}]</span>;
        return (
          <button
            key={i}
            type="button"
            onClick={() => onCite(passage)}
            aria-label={`Open source ${segment.n}: ${passage.doc_id}`}
            className="mx-0.5 rounded bg-accent px-1.5 text-xs font-semibold text-accent-foreground align-super hover:opacity-80"
          >
            {segment.n}
          </button>
        );
      })}
    </p>
  );
}
