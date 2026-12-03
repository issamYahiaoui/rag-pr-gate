import Link from "next/link";

import { Card } from "@/components/ui/card";
import { type RecordedRun, formatDelta, formatMetric } from "@/lib/recorded";

/** One recorded gate run: verdict, the metric table it posted, and the cases that flipped. */
export function GateRun({ run, step }: { run: RecordedRun; step: number }) {
  const verdict = run.passed ? "passed" : "failed";
  return (
    <Card className="space-y-4">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 className={`state ${run.passed ? "ok" : "fail"} text-xl`}>
          Step {step}: gate {verdict}
        </h2>
        <a className="meta underline" href={run.run_url}>
          Actions run · commit {run.commit.slice(0, 7)}
        </a>
      </div>
      <p className="text-sm">{run.summary}</p>
      <div className="scroll">
        <table>
          <caption className="sr">Gate metrics, main against the pull request</caption>
          <thead>
            <tr>
              <th>Metric</th>
              <th className="num">main</th>
              <th className="num">this PR</th>
              <th className="num">Δ</th>
            </tr>
          </thead>
          <tbody>
            {run.metrics.map((m) => (
              <tr key={m.metric}>
                <td>
                  {m.label}
                  {m.failed ? (
                    <span className="state fail mt-1 flex text-xs">beyond the threshold</span>
                  ) : null}
                </td>
                <td className="num font-mono">{formatMetric(m.base)}</td>
                <td className="num font-mono">{formatMetric(m.head)}</td>
                <td className={`num font-mono ${m.failed ? "font-semibold" : ""}`}>{formatDelta(m.delta)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {run.changed_cases.length > 0 ? (
        <div className="space-y-2 text-sm">
          <p className="muted">
            Questions whose evidence passage{" "}
            {run.changed_cases.every((c) => c.change === "lost") ? "fell out of" : "moved in or out of"} the
            top results:
          </p>
          <ul className="space-y-1">
            {run.changed_cases.map((c) => (
              <li key={c.id} className="flex flex-wrap items-baseline gap-x-2">
                <span>
                  <code>{c.id}</code> {c.change}: {c.question}
                </span>
                <Link className="meta underline" href={`/#q=${encodeURIComponent(c.question)}`}>
                  Ask it live
                </Link>
              </li>
            ))}
          </ul>
        </div>
      ) : (
        <p className="muted text-sm">No question changed its result.</p>
      )}
    </Card>
  );
}
