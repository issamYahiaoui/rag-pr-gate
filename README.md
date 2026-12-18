<p align="center">
  <img src="assets/banner-light.svg#gh-light-mode-only" alt="Gatekeeper: no retrieval change merges without its effect on recall and citation correctness showing up on the pull request" width="100%">
  <img src="assets/banner-dark.svg#gh-dark-mode-only" alt="Gatekeeper: no retrieval change merges without its effect on recall and citation correctness showing up on the pull request" width="100%">
</p>

<p align="center"><b><a href="https://rag-pr-gate-web.mr-issam-yahiaoui.workers.dev">Try it in your browser</a></b>: ask the httpx docs and get cited answers, or <a href="https://rag-pr-gate-web.mr-issam-yahiaoui.workers.dev/gate">watch the gate fail, then pass, on a pull request</a>. No install, no sign-up, no key.</p>

# 🚧 Gatekeeper

A RAG service where no retrieval change merges without its effect on recall and citation correctness showing up on the pull request.

[![CI](https://github.com/issamYahiaoui/rag-pr-gate/actions/workflows/ci.yml/badge.svg)](https://github.com/issamYahiaoui/rag-pr-gate/actions/workflows/ci.yml)
![Python 3.12](https://img.shields.io/badge/python-3.12-3776AB)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

<p align="center">
  <img src="assets/demo.gif" alt="Asking the httpx docs how to enable HTTP/2; the answer streams in with a [1] citation, and clicking it opens the source passage with its character offsets" width="900">
</p>

Walkthrough video (83 s, captioned): [`docs/walkthrough.mp4`](docs/walkthrough.mp4). Still image: [`assets/demo.png`](assets/demo.png).
Live demo: [rag-pr-gate-web.mr-issam-yahiaoui.workers.dev](https://rag-pr-gate-web.mr-issam-yahiaoui.workers.dev), deployed to Cloudflare by CI on each release (see [the playground](#the-playground)).

## Quickstart

```sh
git clone https://github.com/issamYahiaoui/rag-pr-gate && cd rag-pr-gate
docker compose up --build        # Qdrant, API on :8000, chat UI on http://localhost:3000
make eval                        # the 50-case eval, offline, no API keys
```

Everything runs on deterministic fakes by default. To use real models, copy `.env.example` to
`.env`, set `GATE_PROVIDER=openai`, `GATE_LLM_BASE_URL` and `GATE_LLM_API_KEY` (any
OpenAI-compatible endpoint), and set `GATE_EMBEDDING_DIMENSIONS` to match the embedding model.
Real providers always run behind the per-address rate limit and a monthly budget (default $5):
every chat, judge and embedding call is checked against this month's spend before it starts and
charged at `GATE_PRICE_*_PER_MTOK` with the tokens the provider reports. Once the budget is
used up, the API answers HTTP 503 with `Retry-After` until the next calendar month (UTC) and
`gate eval` exits with code 3. Set `GATE_BUDGET_FILE` so the spend survives restarts; without
it the spend is kept in memory. The call that crosses the budget still completes, so spend can
exceed it by the cost of the calls already running.

## The headline number

On the 50-case eval over the httpx docs, the hand-rolled hybrid retriever finds the evidence
passage in the top 5 for **96%** of questions (MRR 0.792), and **64%** of answers cite only
passages that hold the evidence. Those numbers are with the offline fakes (a hashing embedder and
an extractive answerer), so they measure the retrieval logic, not a model.

Reproduce: `make eval` (writes `reports/head.json`). With real models: set `GATE_PROVIDER=openai`
and the keys above, then `make eval`. In CI, the manually dispatched
[`Real-model eval`](.github/workflows/real-eval.yml) workflow does the same when the
`GATE_LLM_API_KEY` secret is set (base URL from the `GATE_LLM_BASE_URL` variable, models as
inputs), commits `bench/results/eval-real.json`, and adds its recall, MRR, citation correctness
and faithfulness rows, with the models, commit and date, to the table below. Until it has run,
the table shows only the fake-model numbers.

## By the numbers

<!-- STATS:START -->
| Metric | Value | How it was measured |
|---|---|---|
| Source lines | 2,619 Python, 837 TypeScript | `scc` over backend/src, web/app, web/components, web/lib, deploy/api/src |
| Test lines | 1,652 Python, 180 TypeScript | `scc` over backend/tests, backend/trail, web/tests |
| Tests | 172 Python, 16 web | `pytest --collect-only`, `it(` in web/tests |
| Line coverage (Python) | 96.5% | `pytest --cov` in `make stats` |
| Test suite wall time | 40.6 s Python, 1.8 s web | `make stats`, same machine as the benchmark |
| Direct runtime dependencies | 15 Python, 11 web | `backend/pyproject.toml`, `web/package.json` |
| API Docker image | 527 MB | uncompressed layer sizes from `docker history` of `rag-pr-gate-api:local` (`make image`) |
| Recall@5 | 0.960 | `make bench`: 50 cases, k=5, provider `fake`, markdown chunker; commit `4ad5528` |
| MRR | 0.792 | `make bench`: 50 cases, k=5, provider `fake`, markdown chunker; commit `4ad5528` |
| Citation correctness | 0.680 | `make bench`: 50 cases, k=5, provider `fake`, markdown chunker; commit `4ad5528` |
| Eval duration | 0.5 s | `make bench`: 50 cases, k=5, provider `fake`, markdown chunker; commit `4ad5528` |
| Retrieval latency, hand-rolled | p50 6.24 ms, p95 6.67 ms | `make bench`: 200 runs after 20 warm-up, fake embedder with a fixed 5 ms delay, 170 chunks, k=5; x86_64 Linux, 4 CPUs, Python 3.12.3, commit `4ad5528`, 2026-12-16 |
| Retrieval overhead, hand-rolled | p50 1.24 ms, p95 1.67 ms | latency minus the fixed embedding delay |
| Retrieval latency, LlamaIndex | p50 7.78 ms, p95 8.30 ms | `make bench`: 200 runs after 20 warm-up, fake embedder with a fixed 5 ms delay, 170 chunks, k=5; x86_64 Linux, 4 CPUs, Python 3.12.3, commit `4ad5528`, 2026-12-16 |
| Retrieval overhead, LlamaIndex | p50 2.78 ms, p95 3.30 ms | latency minus the fixed embedding delay |
| Recall@5, model reranker | 0.940 | `make bench`: `gate eval --rerank model`, 50 cases, k=5, provider `fake`; commit `4ad5528` |
| MRR, model reranker | 0.863 | `make bench`: `gate eval --rerank model`, 50 cases, k=5, provider `fake`; commit `4ad5528` |
| Citation correctness, model reranker | 0.720 | `make bench`: `gate eval --rerank model`, 50 cases, k=5, provider `fake`; commit `4ad5528` |

Raw results: [`bench/results/`](bench/results/), [`stats/stats.json`](stats/stats.json). Regenerate with `make bench stats`.
<!-- STATS:END -->

## How it works

```mermaid
flowchart LR
  subgraph Ingest
    D[Markdown / PDF<br/>dir or public URL] --> C[Chunker<br/>markdown or fixed]
    C --> E[Embedder port]
  end
  E --> Q[(Qdrant)]
  C --> B[BM25 index]
  subgraph "Retriever port"
    H[Hand-rolled:<br/>dense + BM25 → RRF<br/>optional rerank]
    L[LlamaIndex:<br/>VectorStoreIndex + BM25Retriever<br/>QueryFusionRetriever]
  end
  Q --> H
  B --> H
  Q --> L
  B --> L
  U[Next.js chat<br/>useChat] -- "AI SDK UI stream" --> A[Pydantic AI agent<br/>tool: search_docs]
  A --> H
  A -- "answer with [n]" --> U
  U -- "click [n]" --> P[GET /api/passages/id]
  G[gate eval / compare] --> A
  M[MCP client<br/>any agent] -- "gate mcp<br/>tool: search_docs" --> H
  G -- "recall@k, MRR,<br/>citation correctness,<br/>faithfulness (judge port)" --> PR[PR comment<br/>fail on drop]
```

1. **Ingest.** Markdown and PDF files (or a public URL; private and link-local addresses are
   refused) are split by a pluggable chunking strategy. Each chunk keeps its exact character
   offsets in the source document.
2. **Retrieve.** Two implementations of one `Retriever` port pass the same contract tests: a
   hand-rolled hybrid (Qdrant dense search plus in-process BM25, reciprocal rank fusion, optional
   reranker) and a LlamaIndex one (`VectorStoreIndex` on LlamaIndex's `QdrantVectorStore` plus
   `BM25Retriever` under `QueryFusionRetriever`). Both keep their vectors on the same Qdrant
   (`GATE_QDRANT_URL`), each in its own collection (`GATE_COLLECTION` and
   `<GATE_COLLECTION>-llamaindex`), and both get embeddings from the same `Embedder` port. The hand-rolled
   retriever reranks its 20 fused candidates when `GATE_RERANK=true`: by query-term coverage
   (`GATE_RERANKER=overlap`), or by a chat model that grades each passage from 0 to 10 as
   validated structured output (`GATE_RERANKER=model`, model `GATE_RERANK_MODEL`). Ties keep
   the fused order. Offline, a deterministic fake grades passages by matching query terms and
   adjacent term pairs; `make bench` writes its eval to `bench/results/eval-rerank.json`.
3. **Answer.** A Pydantic AI agent calls `search_docs`, then answers citing passages as `[n]`.
   The API streams it in the AI SDK UI message stream; the UI turns each `[n]` into a button that
   opens the passage.
4. **Gate.** `gate eval` runs the 50 cases through the same agent. A retrieved chunk is relevant
   when it covers the case's quoted evidence span, so the eval set survives chunking changes.
   On a pull request touching retrieval, the workflow evaluates main and the PR with both
   retrievers, posts the diff as one sticky comment with a table per retriever, and fails if any
   metric of either drops by more than 0.02. Both are gated because they share chunking, the
   corpus and the eval set: a change there can help one and hurt the other. `make gate` runs the
   same comparison locally against `reports/base-<retriever>.json`. With 50 cases one
   question that flips moves recall by 0.02, so each delta carries a 95% bootstrap interval
   (paired over the cases both branches scored, seeded, so the same reports give the same
   interval). A drop whose interval contains zero is marked "inside the noise"; the threshold
   still decides pass or fail. Below the metrics, the comment lists every case whose scores
   moved, regressions first: the question, the rank of its evidence passage on main and on the
   PR (or "not in top k"), and whether the evidence or the citations were lost or gained.
5. **Agent runs.** The same job runs `backend/trail`, a pytest suite that asks the agent each
   eval question with both retrievers and asserts on the run with
   [trajassert](https://github.com/issamYahiaoui/agent-trajectory-evals): `search_docs` was called
   once, with the user's question, returned the evidence passage, and every citation points at
   it. The [Trail score diff](https://github.com/issamYahiaoui/agent-trajectory-evals) Action
   compares the share of checks passed with the base branch's and fails on a drop of more than
   one point (four of the 400 checks). Its table goes to the job summary, so the pull request
   keeps one comment. `make trail` runs the suite locally.

**The gate at work.** [Pull request #2](https://github.com/issamYahiaoui/rag-pr-gate/pull/2)
narrowed the fusion candidate pool from 20 to 15 per ranking. The gate
[failed](https://github.com/issamYahiaoui/rag-pr-gate/actions/runs/46829969010) on that commit:
recall@5 fell from 0.960 to 0.900, with three questions losing their evidence passage. Later
commits restored the pool and named its default once (`DEFAULT_CANDIDATES` in
`domain/fusion.py`), and the gate passed on the same pull request with no metric change. The
sticky comment shows the latest result; both runs are in the pull request's checks. The gate runs
only when the pull request's net diff touches retrieval code, the corpus or the eval set.

### The playground

The [live site](https://rag-pr-gate-web.mr-issam-yahiaoui.workers.dev) is the same Next.js UI and
FastAPI service as `docker compose up`, deployed by the release workflow: the API runs in a
Cloudflare Container, the UI on Workers.

- **Ask the docs** (`/`) opens with "How do I enable HTTP/2?" already answered, offers three
  example questions and takes your own. Retrieval is the real hand-rolled hybrid retriever; answers
  come from the offline extractive answerer, so the demo spends no LLM tokens. For a "how"
  question it quotes the instruction that leads into a code example, with the example when it is
  one line; for any other question it quotes a statement.
- **The gate on a pull request** (`/gate`) shows pull request #2 failing, then passing. That page
  is recorded, and says so: `scripts/record_gate.py` writes it from `gate eval` reports of the
  pull request's commits, compared with the gate's own `compare`. Each lost question links to the
  live chat.
- Nothing you type is stored and there are no analytics. A question passed as `/#q=…` stays in
  the browser. The public API allows 60 `/api/` requests a minute per address (then HTTP 429),
  64 kB request bodies and 30 s per request, and has URL ingestion turned off
  (`GATE_RATE_LIMIT_PER_MINUTE`, `GATE_MAX_BODY_BYTES`, `GATE_REQUEST_TIMEOUT_S`,
  `GATE_INGEST_ENABLED` in [`.env.example`](.env.example)).
- CI drives both pages with Playwright on desktop and phone viewports (`pnpm e2e` in `web/`), and
  the post-deploy smoke test checks the live pages.
- The UI is black and white, with one violet accent on the primary button, the current nav item and the focus ring: dark by default, with a sun icon that switches to light and
  remembers the choice in your browser. A state such as "gate failed" is a shape plus a word,
  never a colour. Code, tables and source passages sit in titled blocks with a copy control;
  table columns sort by their header. The stylesheet, script and fonts are served by the site
  itself, from [`web/styles/ink/`](web/styles/ink) and [`web/public/ink/`](web/public/ink) (fonts
  under the SIL Open Font License, see `OFL.txt`), and are refreshed unchanged with `make ink`;
  project rules live in [`web/app/globals.css`](web/app/globals.css). Spacing comes from one
  scale, and the e2e suite checks the page edges and section rhythm in a browser.

### Use the retriever from another agent (MCP)

`gate mcp` serves the retriever as an MCP tool, `search_docs`, built with
[FastMCP](https://github.com/PrefectHQ/fastmcp). It indexes the corpus on start-up and returns
the same numbered passages the chat agent sees, so an agent in any MCP-capable harness can
answer and cite `[n]` the same way. The tool is read-only, takes `query` (1 to 2,000
characters) and an optional `k` (1 to 50, default `GATE_TOP_K`), and returns the retriever's
name and the passages, best first.

```sh
uv run --project backend --extra mcp gate mcp                    # stdio, for a client that starts it
uv run --project backend --extra mcp gate mcp --transport http   # Streamable HTTP on :8001/mcp
```

A client that launches servers from a JSON config points at the same command:

```json
{ "mcpServers": { "gatekeeper": {
  "command": "uv",
  "args": ["run", "--project", "/path/to/rag-pr-gate/backend", "--extra", "mcp", "gate", "mcp"]
} } }
```

FastMCP is the optional `mcp` extra, so the API image does not carry it. The server reads the
same `GATE_*` settings as the API (`--retriever llamaindex` and `--top-k` override two of them),
so with fakes it needs no keys. Real providers count against the same monthly
budget as the API (shared with it through `GATE_BUDGET_FILE`); once it is used up the tool
returns an error instead of passages. The HTTP transport binds to localhost and has no
authentication or rate limit: put it behind your own gateway before exposing it.
`backend/tests/integration/test_mcp_server.py` connects a client in memory and over stdio, lists
the tool and checks the passages it returns.

Observability: `docker compose --profile obs up` adds Grafana LGTM on http://localhost:3001 with
the [Gatekeeper dashboard](ops/grafana/dashboards/gatekeeper.json): retrieval latency, time to
first token, LLM call duration, tokens, chat errors, and eval scores over time from
`gen_ai.evaluation.result` events. `make obs-check` brings that stack up, sends chat and retrieval
traffic and one eval run, and fails if any dashboard query returns no data; CI runs it on every
pull request, so a renamed metric shows up as a red check instead of an empty panel.

## Design decisions and tradeoffs

- **Relevance by character span, not chunk id** ([ADR 2](docs/adr/0002-span-based-relevance.md)).
  The eval keeps working when the thing under test, chunking, changes.
- **One agent for the UI and the eval** ([ADR 3](docs/adr/0003-pydantic-ai-agent-and-ui-stream.md)).
  Citation correctness is measured on the answers users see.
- **Ports and adapters** ([ADR 1](docs/adr/0001-ports-and-adapters.md)). Retrievers, chunkers,
  embedders and judges are strategies chosen in one composition root.
- **Fakes first.** CI needs no keys. The cost: the fake answerer is extractive, so its
  faithfulness is near 1 by construction and only the LLM judge with a real model makes that
  metric informative.
- **BM25 in memory.** Simple and fast at this corpus size (170 chunks); both retrievers rebuild
  it from their Qdrant collection on restart (`restore()`). It will not scale to millions of
  chunks.
- **The metric gate stays local; agent runs go through the Trail Action**
  ([ADR 5](docs/adr/0005-gate-and-releases.md)). The Action scores pytest checks, so it gates
  what the agent did per question; recall, MRR, the bootstrap intervals and the per-case table
  stay in `gate compare`, whose comment does not change. The Action and `trajassert` are pinned
  to the same release (`v0.12.0`), since the Action calls the installed CLI.
- **A two-stage API image.** uv resolves the virtualenv in a builder stage with its download
  cache in a BuildKit cache mount; the runtime stage copies only the virtualenv. That took the
  image from 880 MB to 527 MB. Most of what is left is LlamaIndex's transitive dependencies
  (numpy, SQLAlchemy, NLTK data, networkx). CI fails a pull request that pushes the image
  over 600 MB (`scripts/image_size.py`).
- **Telemetry pinned to GenAI semconv v0.1.0** ([ADR 4](docs/adr/0004-observability.md)).

## Comparison

| Tool | What it does well | Difference |
|---|---|---|
| [Ragas](https://github.com/explodinggradients/ragas) | Many RAG metrics, LLM-judged and classic | A metrics library; no PR gate and no main-vs-PR diff |
| [DeepEval](https://github.com/confident-ai/deepeval) | pytest-style LLM tests in CI | Pass and fail per test; no diff against main, citations not checked against a passage |
| [promptfoo](https://github.com/promptfoo/promptfoo) | Before/after views of prompt changes, a GitHub Action | Centred on prompts and outputs, not on retrieval ranking and citation targets |
| [TruLens](https://github.com/truera/trulens) | Feedback functions and tracing for RAG | An observability and eval toolkit; no merge gate |

Gatekeeper is a reference application, not a library: use it to see the whole loop working, then
lift the gate (`domain/gate.py`, `domain/evaluation.py`, `.github/workflows/gate.yml`) into your
own service.

## When not to use this

- You need a RAG product: there is no multi-tenancy, no document permissions and no agentic
  multi-hop retrieval, by design.
- Your corpus is large: both retrievers keep a BM25 index in process beside their Qdrant vectors.
- You need non-English retrieval: the tokenizer, stopwords and plural folding are English-only.
- You want a model-quality number without keys: the offline numbers measure retrieval logic;
  answer quality needs a real model.

> [!NOTE]
> The eval set (`evals/cases.jsonl`) was written against the vendored httpx docs at commit
> `e347fb5`. Each case quotes its evidence verbatim; a corpus update that removes a quote fails the
> eval loudly rather than scoring it zero.

## Contributing

Bug reports and ideas are welcome in [issues](https://github.com/issamYahiaoui/rag-pr-gate/issues). Changes per release are in [`CHANGELOG.md`](CHANGELOG.md).

## License

MIT, see [`LICENSE`](LICENSE). The corpus in `corpus/httpx/` is the httpx documentation,
BSD 3-Clause, Copyright © 2019 Encode OSS Ltd; see [`corpus/README.md`](corpus/README.md).

<!-- SERIES:START -->
## Part of a series

Small, measured pieces of the agent stack. Each works alone and plugs into the next.

| | Repo | What it is |
|---|---|---|
| 📼 Tape | [`llm-replay-proxy`](https://github.com/issamYahiaoui/llm-replay-proxy) | Record real LLM API traffic once, replay it byte for byte in tests, in any language. |
| 🧰 Once | [`tool-once`](https://github.com/issamYahiaoui/tool-once) | Define an agent tool once in TypeScript; use it in every SDK and over MCP. |
| 🤺 Shootout | [`agent-harness-shootout`](https://github.com/issamYahiaoui/agent-harness-shootout) | The same ten agent tasks run through five harnesses, with trajectories, tokens, latency and success side by side. |
| 👣 Trail | [`agent-trajectory-evals`](https://github.com/issamYahiaoui/agent-trajectory-evals) | pytest assertions for what an agent did, not just what it said, with the score change posted on every pull request. |
| 📒 Ledger | [`agent-memory-ledger`](https://github.com/issamYahiaoui/agent-memory-ledger) | A memory service for agents where every write records why it happened and every recall shows its score. |
| 🎧 Callsift | [`callsift`](https://github.com/issamYahiaoui/callsift) | Classify call recordings into a strict QA schema using several engines fused by deterministic rules, with reproducible evals. |
| **🚧 Gatekeeper** | [`rag-pr-gate`](https://github.com/issamYahiaoui/rag-pr-gate) | A RAG service where no retrieval change merges without its effect on recall and citation correctness showing up on the pull request. |
| ✍️ Countersign | [`agent-tool-confirm`](https://github.com/issamYahiaoui/agent-tool-confirm) | Human approval for destructive agent tool calls, as a small library: the model cannot change the arguments between preview and execution. |
| ⏱️ Stopwatch | [`voice-latency-bench`](https://github.com/issamYahiaoui/voice-latency-bench) | How much latency does your voice agent framework add, and how do Arabic and English compare? |
| 📞 Caller | [`voice-agent-evals`](https://github.com/issamYahiaoui/voice-agent-evals) | Regression tests for voice agents with pre-recorded callers, so the same call is placed the same way every time. |
| 🔦 Beacon | [`agent-observability-grafana`](https://github.com/issamYahiaoui/agent-observability-grafana) | One Grafana stack for agents built on any SDK: collector rules that normalise each SDK's telemetry to the OpenTelemetry GenAI conventions, and dashboards built only on those names. |
| ✂️ Tailor | [`llm-context-fit`](https://github.com/issamYahiaoui/llm-context-fit) | Fit a conversation into a token budget without breaking it: tool results are cut by whole records, stay valid JSON, and say how much was removed. |
| 🧹 Thrift | [`prompt-cache-lint`](https://github.com/issamYahiaoui/prompt-cache-lint) | Find what breaks your prompt cache, offline, in CI, and put a price on it. |
| ⚖️ Verdict | [`llm-decide`](https://github.com/issamYahiaoui/llm-decide) | Ask a model a typed question and get probabilities, not prose. |
| 🚪 Open Door | [`ai-crawl-readiness`](https://github.com/issamYahiaoui/ai-crawl-readiness) | Can AI crawlers and answer engines actually read your site? One binary, one score, with evidence. |
| 🧱 Stack | [`agent-stack`](https://github.com/issamYahiaoui/agent-stack) | The whole series running together from one compose file. |
<!-- SERIES:END -->
