import type { Metadata } from "next";

import { GateRun } from "@/components/gate-run";
import { CodeBlock } from "@/components/ink/blocks";
import { SiteNav } from "@/components/site-nav";
import { recordedGate } from "@/lib/recorded";

export const metadata: Metadata = {
  title: "The gate on a pull request · Gatekeeper",
  description: "A recorded pull request where the retrieval gate failed, then passed.",
};

export default function GatePage() {
  const { pull_request: pr, eval: ev, runs, recorded_on: recordedOn } = recordedGate;
  const failed = runs.find((run) => !run.passed) ?? runs[0]!;
  const reproduce = [
    "cd backend",
    `git checkout ${ev.base_commit.slice(0, 7)}   # main`,
    `uv run gate eval --retriever ${ev.retriever} --top-k ${ev.k} --out /tmp/base.json`,
    `git checkout ${failed.commit.slice(0, 7)}   # the pull request`,
    `uv run gate eval --retriever ${ev.retriever} --top-k ${ev.k} --out /tmp/head.json`,
    `uv run gate compare --base /tmp/base.json --head /tmp/head.json --threshold ${ev.threshold}`,
  ].join("\n");

  return (
    <main id="main" className="wrap page">
      <section className="section">
        <SiteNav current="/gate" />
        <div className="section-head">
          <h1>
            The gate on <a href={pr.url}>pull request #{pr.number}</a>
          </h1>
          <p className="lead">
            {pr.title}. On every pull request that touches retrieval, the gate evaluates main and the pull
            request and posts the difference. A drop of more than {ev.threshold.toFixed(3)} in any metric
            fails the check, so the change cannot merge until it is fixed.
          </p>
        </div>
        <p className="note">
          <strong>Recorded, not live.</strong> These are the gate&apos;s results on {recordedOn}, from the{" "}
          {ev.cases}-case eval at k={ev.k} on the offline fake models. They are deterministic, so anyone can
          reproduce them on the same commits.
        </p>
      </section>
      {runs.map((run, i) => (
        <GateRun key={run.commit} run={run} step={i + 1} />
      ))}
      <section className="section" aria-labelledby="reproduce">
        <div className="section-head">
          <h2 id="reproduce">Reproduce it</h2>
          <p className="muted">
            From a clone of the repository, with no API keys: the fakes are the default.
          </p>
        </div>
        <CodeBlock title="shell" lang="sh" code={reproduce} wrap />
      </section>
    </main>
  );
}
