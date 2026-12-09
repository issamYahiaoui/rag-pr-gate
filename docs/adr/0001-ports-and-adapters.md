# 1. Ports and adapters, with the retriever as the central port

Status: accepted

## Context

The point of the repo is to compare retrieval changes. Two retrievers (hand-rolled and
LlamaIndex) must be swappable without touching the eval, the API or the UI, and every LLM and
embedding call must run against a deterministic fake in CI.

## Decision

`domain/` holds entities and pure logic (chunking, BM25, rank fusion, metrics, the gate
decision). `application/` holds the use cases (ingest, eval, bench) and the ports: `Retriever`,
`Embedder`, `VectorStore`, `Reranker`, `Answerer`, `Judge`, `DocumentSource`. `adapters/`
implements them; `bootstrap.py` is the only place that chooses implementations. Three thin
transports sit on top: the HTTP API (`api/`), the `gate` command line (`cli/`) and an MCP server
(`mcp_server/`) that exposes the `Retriever` port as the `search_docs` tool, built with FastMCP
rather than a hand-written protocol layer.

Patterns, each removing a concrete problem:

- **Strategy** for chunking (`ChunkingStrategy`) and for retrieval (`Retriever`), so either is a
  config value and the gate can compare them.
- **Registry** (`CHUNKERS`) so a new chunker is one entry, not a new branch in config code.
- **Adapter** for Qdrant, LlamaIndex, Pydantic AI and the OpenAI-compatible endpoints.
- **Decorator** (`InstrumentedRetriever`) adds a span and a latency metric to any retriever.

## Consequences

Both retrievers pass one contract suite (`tests/contract/`). The domain package imports no
framework. The cost is a few small files more than a single-module script would need.
