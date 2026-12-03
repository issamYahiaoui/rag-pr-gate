import { CircleCheck, CircleX } from "lucide-react";
import Link from "next/link";

import { Card } from "@/components/ui/card";
import { type RecordedRun, formatDelta, formatMetric } from "@/lib/recorded";

/** One recorded gate run: verdict, the metric table it posted, and the cases that flipped. */
export function GateRun({ run, step }: { run: RecordedRun; step: number }) {
  const verdict = run.passed ? "passed" : "failed";
  return (
    <Card className="space-y-3">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h3
          className={`flex items-center gap-2 font-semibold ${run.passed ? "text-green-700 dark:text-green-400" : "text-red-700 dark:text-red-400"}`}
        >
          {run.passed ? <CircleCheck className="h-4 w-4" /> : <CircleX className="h-4 w-4" />}
          Step {step}: gate {verdict}
        </h3>
        <a className="text-xs text-muted-foreground underline" href={run.run_url}>
          Actions run · commit {run.commit.slice(0, 7)}
        </a>
      </div>
      <p className="text-sm">{run.summary}</p>
      <div className="overflow-x-auto">
        <table className="w-full min-w-[22rem] text-sm">
          <caption className="sr-only">Gate metrics, main against the pull request</caption>
          <thead>
            <tr className="border-b border-border text-left text-muted-foreground">
              <th className="py-1 pr-2 font-medium">Metric</th>
              <th className="px-2 py-1 text-right font-medium">main</th>
              <th className="px-2 py-1 text-right font-medium">this PR</th>
              <th className="py-1 pl-2 text-right font-medium">Δ</th>
            </tr>
          </thead>
          <tbody className="font-mono">
            {run.metrics.map((m) => (
              <tr key={m.metric} className="border-b border-border last:border-0">
                <td className="py-1 pr-2 font-sans">{m.label}</td>
                <td className="px-2 py-1 text-right">{formatMetric(m.base)}</td>
                <td className="px-2 py-1 text-right">{formatMetric(m.head)}</td>
                <td
                  className={`py-1 pl-2 text-right ${m.failed ? "font-semibold text-red-700 dark:text-red-400" : ""}`}
                >
                  {formatDelta(m.delta)}
                  {m.failed ? <span className="sr-only"> (beyond the threshold)</span> : null}
                  {m.failed ? <span aria-hidden="true"> ✗</span> : null}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {run.changed_cases.length > 0 ? (
        <div className="space-y-1 text-sm">
          <p className="text-muted-foreground">
            Questions whose evidence passage{" "}
            {run.changed_cases.every((c) => c.change === "lost") ? "fell out of" : "moved in or out of"} the
            top results:
          </p>
          <ul className="space-y-1">
            {run.changed_cases.map((c) => (
              <li key={c.id} className="flex flex-wrap items-baseline gap-x-2">
                <span>
                  <code className="text-xs">{c.id}</code> {c.change}: {c.question}
                </span>
                <Link className="text-xs underline" href={`/#q=${encodeURIComponent(c.question)}`}>
                  Ask it live
                </Link>
              </li>
            ))}
          </ul>
        </div>
      ) : (
        <p className="text-sm text-muted-foreground">No question changed its result.</p>
      )}
    </Card>
  );
}
