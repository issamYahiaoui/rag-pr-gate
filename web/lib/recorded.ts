/**
 * A pull request's recorded retrieval-gate runs, for the /gate page. The file is written by
 * scripts/record_gate.py from real `gate eval` reports; this module validates it with Zod.
 */
import { z } from "zod";

import raw from "@/lib/recorded/pr-gate.json";

const metricSchema = z.object({
  metric: z.string(),
  label: z.string(),
  base: z.number().nullable(),
  head: z.number(),
  delta: z.number().nullable(),
  failed: z.boolean(),
});

const runSchema = z.object({
  commit: z.string().regex(/^[0-9a-f]{40}$/),
  summary: z.string(),
  run_url: z.url(),
  passed: z.boolean(),
  metrics: z.array(metricSchema),
  changed_cases: z.array(
    z.object({
      id: z.string(),
      change: z.enum(["lost", "found"]),
      question: z.string(),
      doc_id: z.string(),
    }),
  ),
});

export const recordedGateSchema = z.object({
  pull_request: z.object({ number: z.number().int(), title: z.string(), url: z.url() }),
  recorded_on: z.string(),
  eval: z.object({
    cases: z.number().int(),
    k: z.number().int(),
    provider: z.string(),
    retriever: z.string(),
    threshold: z.number(),
    base_commit: z.string(),
  }),
  runs: z.array(runSchema).min(1),
});
export type RecordedGate = z.infer<typeof recordedGateSchema>;
export type RecordedRun = z.infer<typeof runSchema>;

export const recordedGate: RecordedGate = recordedGateSchema.parse(raw);

export function formatMetric(value: number | null): string {
  return value === null ? "n/a" : value.toFixed(3);
}

export function formatDelta(delta: number | null): string {
  if (delta === null) return "new";
  const sign = delta > 0 ? "+" : delta < 0 ? "−" : "±";
  return `${sign}${Math.abs(delta).toFixed(3)}`;
}
