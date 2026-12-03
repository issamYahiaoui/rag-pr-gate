"use client";

import { type ReactNode, useState } from "react";

import { type Ink, fallbackCompare, useInk } from "@/lib/ink";

/** The design system's copy control: copies `text` and says so for a moment. */
export function CopyButton({ text }: { text: string }) {
  const [said, setSaid] = useState("Copy");
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text);
      setSaid("Copied");
    } catch {
      setSaid("Blocked");
    }
    window.setTimeout(() => setSaid("Copy"), 1600);
  };
  return (
    <button type="button" className="copy" aria-live="polite" onClick={() => void copy()}>
      {said}
    </button>
  );
}

/** A titled frame around code, a tree or a table. `copy` adds a copy control to the title bar. */
export function Block({
  title,
  copy,
  className,
  children,
}: {
  title: ReactNode;
  copy?: string;
  className?: string;
  children: ReactNode;
}) {
  return (
    <figure className={className ? `block ${className}` : "block"}>
      <figcaption>
        <span>{title}</span>
        {copy === undefined ? null : <CopyButton text={copy} />}
      </figcaption>
      {children}
    </figure>
  );
}

function highlight(ink: Ink | null, source: string, lang: string): ReactNode {
  if (!ink || !lang) return source;
  return ink.tokens(source, lang).map(([kind, text], i) =>
    kind ? (
      <span key={i} className={`t-${kind}`}>
        {text}
      </span>
    ) : (
      text
    ),
  );
}

/**
 * Code in a block with a copy control. Highlighting (shade and slant, never hue) comes from the
 * design system's tokenizer; the element has no `data-lang`, so the script leaves it to React.
 */
export function CodeBlock({
  title,
  code,
  lang = "",
  wrap = false,
}: {
  title: ReactNode;
  code: string;
  lang?: string;
  wrap?: boolean;
}) {
  const ink = useInk();
  return (
    <Block title={title} copy={code}>
      <pre className={wrap ? "whitespace-pre-wrap" : undefined} tabIndex={0}>
        <code>{highlight(ink, code, lang)}</code>
      </pre>
    </Block>
  );
}

export interface Column {
  label: string;
  numeric?: boolean;
}

export interface Row {
  key: string;
  cells: ReactNode[];
  /** What each cell sorts by. */
  values: string[];
}

/**
 * Rows of records in a block, sortable by any header. The `data` class sits on the wrapper, not
 * the table, so the design system's script does not also attach its own sorting to React's DOM.
 */
export function DataTable({
  title,
  caption,
  columns,
  rows,
}: {
  title: ReactNode;
  caption: string;
  columns: Column[];
  rows: Row[];
}) {
  const ink = useInk();
  const [sort, setSort] = useState<{ column: number; down: boolean } | null>(null);
  const compare = ink?.compare ?? fallbackCompare;
  const shown = sort
    ? [...rows].sort((a, b) => compare(a.values[sort.column] ?? "", b.values[sort.column] ?? "", sort.down))
    : rows;

  return (
    <Block title={title}>
      <div className="scroll data">
        <table>
          <caption className="sr">{caption}</caption>
          <thead>
            <tr>
              {columns.map((column, i) => (
                <th
                  key={column.label}
                  scope="col"
                  className={column.numeric ? "num" : undefined}
                  aria-sort={sort?.column === i ? (sort.down ? "descending" : "ascending") : undefined}
                >
                  <button
                    type="button"
                    className="sort"
                    onClick={() => setSort({ column: i, down: sort?.column === i && !sort.down })}
                  >
                    {column.label}
                  </button>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {shown.map((row) => (
              <tr key={row.key}>
                {row.cells.map((cell, i) => (
                  <td key={columns[i]?.label ?? i} className={columns[i]?.numeric ? "num" : undefined}>
                    {cell}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Block>
  );
}
