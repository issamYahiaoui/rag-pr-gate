import type { Passage } from "@/lib/api";
import { splitCitations } from "@/lib/api";

/** Answer text with `code` spans, and each `[n]` as a button that opens passage n. */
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
    <p className="answer leading-7 whitespace-pre-wrap">
      {splitCitations(text).map((segment, i) => {
        if (segment.kind === "text") return <span key={i}>{segment.text}</span>;
        if (segment.kind === "code") return <code key={i}>{segment.text}</code>;
        const passage = passages.find((p) => p.n === segment.n);
        if (!passage) return <span key={i}>[{segment.n}]</span>;
        return (
          <button
            key={i}
            type="button"
            onClick={() => onCite(passage)}
            aria-label={`Open source ${segment.n}: ${passage.doc_id}`}
            className="cite"
          >
            {segment.n}
          </button>
        );
      })}
    </p>
  );
}
