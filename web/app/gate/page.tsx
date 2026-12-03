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
    <main className="mx-auto max-w-3xl space-y-6 px-4 py-6 sm:px-6">
      <header className="space-y-2">
        <h1 className="text-lg font-semibold">🚧 Gatekeeper</h1>
        <SiteNav current="/gate" />
      </header>
      <section className="space-y-2">
        <h2 className="text-xl font-semibold">
          The gate on{" "}
          <a className="underline" href={pr.url}>
            pull request #{pr.number}
          </a>
          : {pr.title.charAt(0).toLowerCase() + pr.title.slice(1)}
        </h2>
        <p className="rounded-md border border-border bg-muted px-3 py-2 text-sm">
          <strong>Recorded, not live.</strong> These are the gate&apos;s results on {recordedOn}, from the{" "}
          {ev.cases}-case eval at k={ev.k} on the offline fake models (deterministic, so anyone can reproduce
          them with <code>gate eval</code> on the same commits). Each run links to its GitHub Actions log.
        </p>
        <p className="text-sm text-muted-foreground">
          On every pull request that touches retrieval, the gate evaluates main and the pull request and posts
          the difference. A drop of more than {ev.threshold.toFixed(3)} in any metric fails the check, so the
          change cannot merge until it is fixed.
        </p>
      </section>
      <ol className="space-y-6">
        {runs.map((run, i) => (
          <li key={run.commit}>
            <GateRun run={run} step={i + 1} />
          </li>
        ))}
      </ol>
    </main>
  );
}
