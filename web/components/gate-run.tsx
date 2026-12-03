import Link from "next/link";

import { DataTable } from "@/components/ink/blocks";
import { type RecordedRun, formatDelta, formatMetric } from "@/lib/recorded";

/** One recorded gate run as a page section: verdict, the metric table it posted, the cases that flipped. */
export function GateRun({ run, step }: { run: RecordedRun; step: number }) {
  const verdict = run.passed ? "passed" : "failed";
  const commit = run.commit.slice(0, 7);
  const failing = run.metrics.filter((m) => m.failed).map((m) => m.label);
  return (
    <section className="section" aria-labelledby={`run-${step}`}>
      <div className="section-head">
        <h2 id={`run-${step}`}>
          Step {step}: gate {verdict}
        </h2>
        <p className="muted">{run.summary}</p>
      </div>
      <div className="stack">
        <p className="run-meta">
          <span className={`state ${run.passed ? "ok" : "fail"}`}>
            {`Check ${verdict}${failing.length > 0 ? `: ${failing.join(", ")} fell beyond the threshold` : ""}`}
          </span>
          <a className="meta" href={run.run_url}>
            Actions run for commit <code>{commit}</code>
          </a>
        </p>
        <DataTable
          title={`gate compare · main against ${commit}`}
          caption="Gate metrics, main against the pull request"
          columns={[
            { label: "Metric" },
            { label: "main", numeric: true },
            { label: "PR", numeric: true },
            { label: "Δ", numeric: true },
          ]}
          rows={run.metrics.map((m) => ({
            key: m.metric,
            values: [m.label, String(m.base ?? ""), String(m.head), String(m.delta ?? "")],
            cells: [
              m.label,
              formatMetric(m.base),
              formatMetric(m.head),
              m.failed ? <strong key="delta">{formatDelta(m.delta)}</strong> : formatDelta(m.delta),
            ],
          }))}
        />
        {run.changed_cases.length > 0 ? (
          <DataTable
            title={`${run.changed_cases.length} ${run.changed_cases.length === 1 ? "question" : "questions"} whose evidence ${
              run.changed_cases.every((c) => c.change === "lost") ? "fell out of" : "moved in or out of"
            } the top results`}
            caption="Eval cases whose evidence passage changed rank"
            columns={[{ label: "Case" }, { label: "Change" }, { label: "Question" }]}
            rows={run.changed_cases.map((c) => ({
              key: c.id,
              values: [c.id, c.change, c.question],
              cells: [
                <code key="id">{c.id}</code>,
                c.change,
                <span key="question" className="grid gap-1">
                  {c.question}
                  <Link className="meta" href={`/#q=${encodeURIComponent(c.question)}`}>
                    Ask it live
                  </Link>
                </span>,
              ],
            }))}
          />
        ) : (
          <p className="muted">No question changed its result.</p>
        )}
      </div>
    </section>
  );
}
