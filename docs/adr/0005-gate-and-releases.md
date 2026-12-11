# 5. The gate is a local script; releases and deploys run only in CI

Status: accepted

## Context

The gate should post the eval diff on every pull request touching retrieval, using
`agent-trajectory-evals`' Action when available. That Action is not published yet, and no repo
may import another's source.

## Decision

`gate compare` produces the same shape the Action is meant to post: a sticky Markdown comment
(marker `<!-- rag-pr-gate -->`) with each metric on main, on the PR, and the delta, failing on a
drop beyond `GATE_GATE_THRESHOLD` (0.02). The workflow evaluates the PR head and the base commit
in a worktree, each with its own corpus and eval set. Swapping to the Action later is a workflow
change only.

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

Releases: semantic-release on `main` after CI passes, conventional commits enforced by
commitlint, versions kept below 1.0.0 (a `v0.0.0` bootstrap tag and breaking changes mapped to
minor). Deploys: the API image to Cloudflare Containers and the UI to Workers through OpenNext,
both from the release workflow, skipped with a notice when the Cloudflare secrets are absent,
followed by `scripts/smoke.sh` against the live URLs. The public demo runs on fakes, so it
spends no tokens.

## Consequences

Nothing is deployed or published from a developer machine. The API in Containers keeps its index
in memory (Qdrant local mode) and rebuilds it on cold start in about a second with fakes.
