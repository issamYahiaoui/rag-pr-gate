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

/** Asked on page load so a visitor sees a cited answer straight away. */
export const DEFAULT_QUESTION = "How do I enable HTTP/2?";
export const PRESETS = [DEFAULT_QUESTION, "What is the default timeout?", "How do I use a proxy?"];
export const MAX_QUESTION_CHARS = 500;

/** The question to open with: `#q=` when it is a usable question, otherwise the default. */
export function initialQuestion(q: unknown): string {
  const parsed = z.string().trim().min(1).max(MAX_QUESTION_CHARS).safeParse(q);
  return parsed.success ? parsed.data : DEFAULT_QUESTION;
}

/** A message a visitor can act on, for an error thrown while asking the API. */
export function describeError(error: Error): string {
  const status = z.object({ statusCode: z.number() }).safeParse(error);
  if (status.success) {
    const code = status.data.statusCode;
    if (code === 429) return "Too many questions from your address. Wait a minute, then ask again.";
    if (code === 413 || code === 422) return "The server could not accept that question. Try a shorter one.";
    if (code === 504) return "The answer took too long. Ask again.";
    if (code === 503) return "The demo has used up its model budget for this month. Try again next month.";
    return `The demo API answered with HTTP ${code}. Ask again in a moment.`;
  }
  if (error instanceof TypeError)
    return "Could not reach the demo API. It may be waking up; ask again in a few seconds.";
  return error.message;
}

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

export type Segment =
  { kind: "text"; text: string } | { kind: "code"; text: string } | { kind: "cite"; n: number };

/** Splits answer text into plain runs, `code` spans and `[n]` citation markers. */
export function splitCitations(text: string): Segment[] {
  const segments: Segment[] = [];
  let last = 0;
  for (const match of text.matchAll(/`([^`\n]+)`|\[(\d+)\]/g)) {
    const index = match.index;
    if (index > last) segments.push({ kind: "text", text: text.slice(last, index) });
    if (match[1] !== undefined) segments.push({ kind: "code", text: match[1] });
    else segments.push({ kind: "cite", n: Number(match[2]) });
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
