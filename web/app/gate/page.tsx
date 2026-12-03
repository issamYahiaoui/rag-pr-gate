import type { Metadata } from "next";

import { GateRun } from "@/components/gate-run";
import { SiteNav } from "@/components/site-nav";
import { recordedGate } from "@/lib/recorded";

export const metadata: Metadata = {
  title: "The gate on a pull request · Gatekeeper",
  description: "A recorded pull request where the retrieval gate failed, then passed.",
};

export default function GatePage() {
  const { pull_request: pr, eval: ev, runs, recorded_on: recordedOn } = recordedGate;
  return (
    <main id="main" className="wrap max-w-4xl space-y-8 py-8">
      <section className="space-y-4">
        <SiteNav current="/gate" />
        <h1 className="text-3xl sm:text-4xl">
          The gate on{" "}
          <a className="underline" href={pr.url}>
            pull request #{pr.number}
          </a>
          : {pr.title.charAt(0).toLowerCase() + pr.title.slice(1)}
        </h1>
        <p className="note">
          <strong>Recorded, not live.</strong> These are the gate&apos;s results on {recordedOn}, from the{" "}
          {ev.cases}-case eval at k={ev.k} on the offline fake models (deterministic, so anyone can reproduce
          them with <code>gate eval</code> on the same commits). Each run links to its GitHub Actions log.
        </p>
        <p className="muted text-sm">
          On every pull request that touches retrieval, the gate evaluates main and the pull request and posts
          the difference. A drop of more than {ev.threshold.toFixed(3)} in any metric fails the check, so the
          change cannot merge until it is fixed.
        </p>
      </section>
      <ol className="space-y-6 p-0" role="list">
        {runs.map((run, i) => (
          <li key={run.commit}>
            <GateRun run={run} step={i + 1} />
          </li>
        ))}
      </ol>
    </main>
  );
}
