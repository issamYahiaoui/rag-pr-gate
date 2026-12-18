# 5. A local metric gate beside the Trail Action; releases and deploys run only in CI

Status: accepted

## Context

The gate should post the eval diff on every pull request touching retrieval, using
`agent-trajectory-evals`' Action when available. Until v0.12.0 that Action was not published,
and no repo may import another's source, so the gate started as a local script. The Action is
now released, but it does a different job: it runs a pytest suite with `trajassert`, scores the
share of trajectory checks that passed, and compares that one number with the base branch. It
has no notion of recall@k, MRR, bootstrap intervals or a table per retriever.

## Decision

`gate compare` posts a sticky Markdown comment (marker `<!-- rag-pr-gate -->`) with each metric
on main, on the PR, and the delta, failing on a drop beyond `GATE_GATE_THRESHOLD` (0.02). The
workflow evaluates the PR head and the base commit in a worktree, each with its own corpus and
eval set.

Both retrievers are gated, in one comment. They share the chunkers, the corpus, the eval set and
the domain scoring, so a change aimed at one can quietly move the other. `gate compare` takes
one `--head` report per retriever and any number of `--base` reports, and pairs them by the
`retriever` field each report records, not by argument order. The comment gets one table per
retriever under its own heading, and the gate fails if any metric of any retriever drops beyond
the threshold. A retriever with no base report is a first run, as before. Two LlamaIndex
evals add about ten seconds to the job on the offline fakes.

Each delta in the comment carries a 95% bootstrap interval: the case ids both reports share are
resampled 2000 times with a fixed seed, and the interval is the 2.5th to 97.5th percentile of
the mean per-case difference. Pairing the cases removes the variance that comes from how hard
each question is, so the interval is narrower than two independent ones. The interval informs
the reviewer and does not decide the gate: with 50 cases nearly every one-question drop is
inside the noise, and a gate that ignored those would let a run of small regressions through.

A delta says that retrieval got worse, not where. The comment therefore lists every case whose
per-case scores differ between the two reports, worse ones first, with its question (read from
the PR's eval set) and the rank of its evidence passage before and after. The rank is recovered
from the reciprocal rank each report already stores, so a base report written by an older gate
still works and the report format does not change.

The Action runs beside the metric gate, not instead of it. `backend/trail` asks the agent each
eval question with each retriever and asserts four things on the run: `search_docs` was called
once, with the question, it returned a passage that covers the evidence span, and every citation
points at such a passage. The last two are `fact()` checks answered by a deterministic judge that
uses the same span relevance as `gate eval`, so on the same commit they agree with recall@k and
citation correctness case for case. The first two catch agent wiring that the metrics would only
show as a vague drop. The workflow scores the base branch's suite in the base worktree, with the
base's own environment, and hands the Action that file (`base-score-file`): letting the Action
run the base itself would run the base tree against the PR's installed package. The Action's
own comment is off, its table goes to the job summary, and the PR keeps the one
`<!-- rag-pr-gate -->` comment. It fails on a drop of more than one point of the 400 checks,
roughly the two-case tolerance of the metric gate. The Action and the `trajassert` dev
dependency are pinned to the same tag, because the Action calls the CLI installed in the
backend's environment; they move together. `trajassert` is a dev dependency only, so the API
image does not grow.

Releases: semantic-release on `main` after CI passes, conventional commits enforced by
commitlint, versions kept below 1.0.0 (a `v0.0.0` bootstrap tag and breaking changes mapped to
minor). Deploys: the API image to Cloudflare Containers and the UI to Workers through OpenNext,
both from the release workflow, skipped with a notice when the Cloudflare secrets are absent,
followed by `scripts/smoke.sh` against the live URLs. The public demo runs on fakes, so it
spends no tokens.

## Consequences

Nothing is deployed or published from a developer machine. The API in Containers keeps its index
in memory (Qdrant local mode) and rebuilds it on cold start in about a second with fakes.
