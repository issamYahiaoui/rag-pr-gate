/**
 * Typed access to the design system's script, `public/ink/ink.js`, which the layout loads after
 * hydration. React renders the blocks itself with the same markup and classes, and uses the
 * script's pure helpers (`tokens`, `compare`) once it is there. Until then, text is plain and
 * columns sort with a local comparison, so every page reads fully without the script.
 */
import { useSyncExternalStore } from "react";

export type Token = [kind: string, text: string];

export interface Ink {
  tokens(source: string, lang: string): Token[];
  compare(a: string, b: string, down?: boolean): number;
}

declare global {
  interface Window {
    ink?: Ink;
  }
}

function subscribe(onReady: () => void): () => void {
  if (window.ink) return () => {};
  // The script is injected after hydration; poll briefly instead of racing its load event.
  const timer = window.setInterval(() => {
    if (!window.ink) return;
    window.clearInterval(timer);
    onReady();
  }, 50);
  return () => window.clearInterval(timer);
}

/** The loaded design system script, or null while it loads and during server rendering. */
export function useInk(): Ink | null {
  return useSyncExternalStore(
    subscribe,
    () => window.ink ?? null,
    () => null,
  );
}

/** Numbers by value, the rest by name with numeric parts in order, empty cells last. */
export function fallbackCompare(a: string, b: string, down = false): number {
  if (!a || !b) return a ? -1 : b ? 1 : 0;
  const gap = Number(a) - Number(b);
  const order = Number.isNaN(gap) ? a.localeCompare(b, undefined, { numeric: true }) : gap;
  return down ? -order : order;
}
