"""`gate`: run the eval, compare two reports, benchmark retrieval, and serve the MCP tool."""

from __future__ import annotations

import argparse
import asyncio
import os
import platform
import subprocess
import sys
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path

from rag_pr_gate.adapters import telemetry
from rag_pr_gate.adapters.eval_files import ReportIn, load_cases, read_report, write_json
from rag_pr_gate.adapters.fake_embedder import HashingEmbedder
from rag_pr_gate.adapters.hybrid_retriever import HandRolledHybridRetriever
from rag_pr_gate.adapters.llamaindex_retriever import LlamaIndexRetriever
from rag_pr_gate.adapters.qdrant_store import QdrantVectorStore, open_client
from rag_pr_gate.application.bench import measure_retrieval, percentile_stats
from rag_pr_gate.application.evaluate import RunEval
from rag_pr_gate.application.ingest import IngestCorpus, chunk_documents
from rag_pr_gate.application.ports import Retriever
from rag_pr_gate.bootstrap import build_container, chunker_for
from rag_pr_gate.config import Settings
from rag_pr_gate.domain.budget import BudgetExceededError
from rag_pr_gate.domain.gate import RetrieverGate, compare, render_comment

os.environ.setdefault("PYDANTIC_AI_NO_BANNER", "1")


def git_commit() -> str:
    if sha := os.environ.get("GITHUB_SHA"):
        return sha
    try:
        out = subprocess.run(
            ["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=True
        )
    except (OSError, subprocess.CalledProcessError):
        return "unknown"
    return out.stdout.strip()


def provenance(settings: Settings) -> dict[str, object]:
    """What produced a report: the provider, and for real providers the models and the date."""
    data: dict[str, object] = {
        "provider": settings.provider,
        "chunker": settings.chunker,
        "chunk_size": settings.chunk_size,
    }
    if settings.rerank:
        data["reranker"] = settings.reranker
    if settings.provider != "fake":
        models = {
            "chat": settings.chat_model,
            "judge": settings.judge_model,
            "embedding": settings.embedding_model,
        }
        if settings.rerank and settings.reranker == "model":
            models["reranker"] = settings.rerank_model
        data["models"] = models
        data["date"] = datetime.now(UTC).strftime("%Y-%m-%d")
    return data


def _settings(args: argparse.Namespace) -> Settings:
    overrides: dict[str, object] = {}
    if getattr(args, "reranker", None) is not None:
        overrides["rerank"] = True
    for key in ("retriever", "chunker", "chunk_size", "top_k", "reranker"):
        value = getattr(args, key, None)
        if value is not None:
            overrides[key] = value
    return Settings.model_validate(overrides)


async def _eval(args: argparse.Namespace) -> int:
    telemetry.setup()
    settings = _settings(args)
    container = build_container(settings)
    ingest = await IngestCorpus(container.source, chunker_for(settings), container.retriever)()
    cases = load_cases(Path(args.cases) if args.cases else settings.eval_file)
    run = RunEval(container.retriever, container.answerer, container.judge, settings.top_k)
    report = await run(cases, container.source.load())
    commit = git_commit()
    for metric, score in report.metrics.items():
        telemetry.emit_evaluation(metric, score, report.retriever, commit)
    data = report.to_dict() | {
        "commit": commit,
        **provenance(settings),
        "documents": ingest.documents,
        "chunks": ingest.chunks,
    }
    write_json(Path(args.out), data)
    metrics = ", ".join(f"{k}={v:.3f}" for k, v in report.metrics.items())
    print(f"{report.retriever} over {len(cases)} cases (k={report.k}): {metrics}")
    telemetry.shutdown()
    return 0


def _compare(args: argparse.Namespace) -> int:
    heads = [read_report(Path(p)) for p in args.head]
    bases = {r.retriever: r for r in (read_report(Path(p)) for p in args.base if Path(p).exists())}
    names = [h.retriever for h in heads]
    if len(set(names)) != len(names):
        print(f"gate: one --head report per retriever, got {', '.join(names)}", file=sys.stderr)
        return 2
    questions = _questions(args)
    gates = [_gate(bases.get(head.retriever), head, args.threshold, questions) for head in heads]
    markdown = render_comment(gates, git_commit())
    if args.markdown:
        Path(args.markdown).write_text(markdown)
    print(markdown)
    return 0 if all(g.result.passed for g in gates) else 1


def _gate(
    base: ReportIn | None, head: ReportIn, threshold: float, questions: dict[str, str]
) -> RetrieverGate:
    """Compare one retriever's report with the same retriever's report on main, if any."""
    result = compare(
        base.metrics if base else None,
        head.metrics,
        threshold,
        base.case_recall() if base else None,
        head.case_recall(),
        base_scores=base.case_scores() if base else None,
        head_scores=head.case_scores(),
        questions=questions,
    )
    return RetrieverGate(head.retriever, result, head.k, len(head.cases))


def _questions(args: argparse.Namespace) -> dict[str, str]:
    """Case id to question, for the comment's per-case table; empty when the file is missing."""
    path = Path(args.cases) if args.cases else Settings().eval_file
    return {c.case_id: c.question for c in load_cases(path)} if path.exists() else {}


def _bench_retriever(name: str, embedder: HashingEmbedder, settings: Settings) -> Retriever:
    if name == "llamaindex":
        client = open_client(":memory:")
        return LlamaIndexRetriever(embedder, client, "bench", candidates=settings.candidates)
    store = QdrantVectorStore.connect(":memory:", "bench", embedder.dimensions)
    return HandRolledHybridRetriever(embedder, store, candidates=settings.candidates)


async def _bench(args: argparse.Namespace) -> int:
    settings = _settings(args)
    container = build_container(settings)
    documents = container.source.load()
    chunks = chunk_documents(documents, chunker_for(settings))
    queries = [c.question for c in load_cases(settings.eval_file)]
    delay_s = args.fake_delay_ms / 1000
    results: dict[str, object] = {}
    for name in ("handrolled", "llamaindex"):
        embedder = HashingEmbedder(delay_s=delay_s)
        retriever = _bench_retriever(name, embedder, settings)
        await retriever.index(chunks)
        embedder.calls = 0
        samples = await measure_retrieval(
            retriever, queries, settings.top_k, args.runs, args.warmup
        )
        total = percentile_stats(samples)
        overhead = percentile_stats([max(s - delay_s, 0.0) for s in samples])
        results[name] = {"total": asdict(total), "overhead": asdict(overhead)}
    data = {
        "schema_version": "1",
        "commit": git_commit(),
        "date": datetime.now(UTC).strftime("%Y-%m-%d"),
        "machine": _machine(),
        "runs": args.runs,
        "warmup": args.warmup,
        "fake_embedding_delay_ms": args.fake_delay_ms,
        "chunks": len(chunks),
        "k": settings.top_k,
        "retrievers": results,
    }
    write_json(Path(args.out), data)
    print(f"wrote {args.out}")
    return 0


async def _mcp(args: argparse.Namespace) -> int:
    try:  # FastMCP is the optional `mcp` extra, kept out of the API image
        from rag_pr_gate.mcp_server.server import build_mcp_server  # noqa: PLC0415
    except ModuleNotFoundError as exc:
        print(f"gate: {exc.name} is missing; install the `mcp` extra", file=sys.stderr)
        return 2
    telemetry.setup()
    server = build_mcp_server(build_container(_settings(args)))
    try:
        if args.transport == "stdio":
            await server.run_async(transport="stdio", show_banner=False)
        else:
            await server.run_async(
                transport="http", show_banner=False, host=args.host, port=args.port
            )
    finally:
        telemetry.shutdown()
    return 0


def _machine() -> str:
    python = platform.python_version()
    return f"{platform.machine()} {platform.system()}, {os.cpu_count()} CPUs, Python {python}"


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="gate", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    ev = sub.add_parser("eval", help="run the eval set and write a JSON report")
    ev.add_argument("--out", default="reports/head.json")
    ev.add_argument("--cases", default=None)
    ev.add_argument("--retriever", choices=["handrolled", "llamaindex"])
    ev.add_argument("--chunker", choices=["fixed", "markdown"])
    ev.add_argument("--chunk-size", dest="chunk_size", type=int)
    ev.add_argument("--top-k", dest="top_k", type=int)
    ev.add_argument(
        "--rerank",
        dest="reranker",
        choices=["overlap", "model"],
        help="rerank the hand-rolled retriever's candidates (same as GATE_RERANK=true)",
    )

    cmp_ = sub.add_parser(
        "compare", help="compare reports with the base branch's reports, one per retriever"
    )
    cmp_.add_argument(
        "--base",
        action="append",
        default=[],
        help="report from main, repeatable; paired with --head by retriever; missing: first run",
    )
    cmp_.add_argument(
        "--head", action="append", required=True, help="report from this PR, one per retriever"
    )
    cmp_.add_argument("--threshold", type=float, default=Settings().gate_threshold)
    cmp_.add_argument("--markdown", default=None, help="write the PR comment here")
    cmp_.add_argument("--cases", default=None, help="eval set to read each case's question from")

    bench = sub.add_parser("bench", help="benchmark retrieval latency")
    bench.add_argument("--out", default="bench/results/retrieval.json")
    bench.add_argument("--runs", type=int, default=200)
    bench.add_argument("--warmup", type=int, default=20)
    bench.add_argument("--fake-delay-ms", dest="fake_delay_ms", type=float, default=5.0)

    mcp = sub.add_parser("mcp", help="serve search_docs as an MCP tool (stdio by default)")
    mcp.add_argument("--transport", choices=["stdio", "http"], default="stdio")
    mcp.add_argument("--host", default="127.0.0.1", help="http only")
    mcp.add_argument("--port", type=int, default=8001, help="http only; the endpoint is /mcp")
    mcp.add_argument("--retriever", choices=["handrolled", "llamaindex"])
    mcp.add_argument("--top-k", dest="top_k", type=int, help="default k when the call omits it")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    if args.command == "compare":
        return _compare(args)
    runner = {"eval": _eval, "bench": _bench, "mcp": _mcp}[args.command]
    try:
        return asyncio.run(runner(args))
    except BudgetExceededError as exc:
        print(f"gate: {exc}; raise GATE_MONTHLY_BUDGET_USD to continue", file=sys.stderr)
        return 3


if __name__ == "__main__":
    sys.exit(main())
