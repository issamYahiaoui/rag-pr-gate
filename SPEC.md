# Spec: rag-pr-gate

Read `STANDARDS.md` first; it applies to everything here.

## `rag-pr-gate` — 🚧 Gatekeeper

**Pitch.** A RAG service where no retrieval change merges without its effect on recall and citation correctness showing up on the pull request.

**Why it exists.** Existing gates post pass and fail counts; none posts a diff against the
main branch, and none measures whether citations point at the right passage. Shipped as a
reference application, not a package.

**Stack.** Python, FastAPI, Qdrant, LlamaIndex and a hand-rolled retriever, Next.js.

**Scope.**
- Ingest (Markdown and PDF, pluggable chunking), index in Qdrant, retrieve (dense + BM25 hybrid, optional rerank), answer with citations.
- Port `Retriever` with two implementations: hand-rolled and LlamaIndex.
- Corpus: one permissively licensed documentation set (record the license). Eval set: 50 question, answer and source-passage triples.
- Metrics: recall@k, MRR, citation correctness, faithfulness through a judge port.
- CI gate: a pull request touching retrieval runs the eval and posts the diff against main; a drop beyond the threshold fails. Uses `agent-trajectory-evals`' Action when available, otherwise a local script with the same output shape.
- Next.js chat with streamed answers (contract C3) and citations that open the source passage.
- Ingestion fetches public addresses only. Observability per 4.7.

**Out of scope.** Multi-tenant, document permissions, agentic multi-hop retrieval.

**Acceptance.**
- Both retrievers pass the same contract tests.
- The eval is deterministic with fakes in CI and produces the README number with real models.
- The repo history contains one pull request where the gate failed, then passed.

**Milestones**
- [ ] M1 Domain, ports, ingestion and chunking strategies, fakes, CI, compose with Qdrant
- [ ] M2 Hand-rolled hybrid retriever and answer with citations
- [ ] M3 LlamaIndex retriever behind the same port; contract tests
- [ ] M4 Eval set, metrics, CI gate with pull-request diff comment
- [ ] M5 Next.js chat with citations
- [ ] M6 Observability dashboard, README, logo and banner, ADRs
