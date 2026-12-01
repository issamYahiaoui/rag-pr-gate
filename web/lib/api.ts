/**
 * The one module the UI uses to talk to the backend. Every response is parsed with Zod.
 */
import { z } from "zod";

const env = z
  .object({ NEXT_PUBLIC_API_URL: z.url().default("http://localhost:8000") })
  .parse({ NEXT_PUBLIC_API_URL: process.env.NEXT_PUBLIC_API_URL || undefined });

export const API_URL = env.NEXT_PUBLIC_API_URL.replace(/\/$/, "");
export const CHAT_URL = `${API_URL}/api/chat`;
export const SEARCH_TOOL = "search_docs";

export const passageSchema = z.object({
  n: z.number().int().positive(),
  chunk_id: z.string(),
  doc_id: z.string(),
  heading: z.string(),
  text: z.string(),
});
export type Passage = z.infer<typeof passageSchema>;

export const sourcePassageSchema = z.object({
  chunk_id: z.string(),
  doc_id: z.string(),
  heading: z.string(),
  text: z.string(),
  start: z.number().int(),
  end: z.number().int(),
});
export type SourcePassage = z.infer<typeof sourcePassageSchema>;

/** Validates the `search_docs` tool output carried in the UI message stream. */
export function parsePassages(output: unknown): Passage[] {
  const result = z.array(passageSchema).safeParse(output);
  return result.success ? result.data : [];
}

export async function fetchPassage(chunkId: string, init?: RequestInit): Promise<SourcePassage> {
  const url = `${API_URL}/api/passages/${encodeURIComponent(chunkId).replace(/%2F/g, "/")}`;
  const response = await fetch(url, init);
  if (!response.ok) throw new Error(`passage ${chunkId}: HTTP ${response.status}`);
  return sourcePassageSchema.parse(await response.json());
}

export type Segment = { kind: "text"; text: string } | { kind: "cite"; n: number };

/** Splits answer text into plain runs and `[n]` citation markers. */
export function splitCitations(text: string): Segment[] {
  const segments: Segment[] = [];
  let last = 0;
  for (const match of text.matchAll(/\[(\d+)\]/g)) {
    const index = match.index;
    if (index > last) segments.push({ kind: "text", text: text.slice(last, index) });
    segments.push({ kind: "cite", n: Number(match[1]) });
    last = index + match[0].length;
  }
  if (last < text.length) segments.push({ kind: "text", text: text.slice(last) });
  return segments;
}

/** Link to the upstream page for a corpus document. */
export function sourceUrl(docId: string): string | null {
  const httpx = /^httpx\/(.+)\.md$/.exec(docId);
  if (httpx)
    return `https://github.com/encode/httpx/blob/e347fb5e93b91f7cf63a575f595f33db8d90fe20/docs/${httpx[1]}.md`;
  return /^https?:\/\//.test(docId) ? docId : null;
}
