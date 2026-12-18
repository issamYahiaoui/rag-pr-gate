"""Generate the README "By the numbers" table. Numbers are measured, never typed.

  --write  measure everything (scc, test suites, coverage, docker image if available),
           store stats/stats.json, and rewrite the README table.
  --render re-render the table from the committed JSON files only (used by the real-model
           eval workflow after it writes bench/results/eval-real.json).
  --check  recompute the deterministic numbers (lines of code, test count, dependencies),
           re-render the table from the committed JSON files, and fail if the README differs.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
STATS = ROOT / "stats" / "stats.json"
BENCH = ROOT / "bench" / "results" / "retrieval.json"
EVAL = ROOT / "bench" / "results" / "eval.json"
EVAL_REAL = ROOT / "bench" / "results" / "eval-real.json"
EVAL_RERANK = ROOT / "bench" / "results" / "eval-rerank.json"
START, END = "<!-- STATS:START -->", "<!-- STATS:END -->"

SOURCE = ["backend/src", "web/app", "web/components", "web/lib", "deploy/api/src"]
TESTS = ["backend/tests", "backend/trail", "web/tests"]


def run(cmd: list[str], cwd: Path = ROOT) -> str:
    return subprocess.run(cmd, cwd=cwd, check=True, capture_output=True, text=True).stdout


def lines_of_code(paths: list[str]) -> dict[str, int]:
    out = json.loads(run(["scc", "--format", "json", "--no-cocomo", *paths]))
    return {lang["Name"]: lang["Code"] for lang in out if lang["Name"] in {"Python", "TypeScript", "TSX"}}


def python_test_count() -> int:
    out = run(["uv", "run", "pytest", "--collect-only", "-q"], cwd=ROOT / "backend")
    match = re.search(r"(\d+) tests? collected", out)
    return int(match.group(1)) if match else 0


def web_test_count() -> int:
    total = 0
    for path in (ROOT / "web" / "tests").glob("*.test.ts*"):
        total += len(re.findall(r"^\s*it\(", path.read_text(), re.MULTILINE))
    return total


def dependencies() -> dict[str, int]:
    py = tomllib.loads((ROOT / "backend" / "pyproject.toml").read_text())["project"]["dependencies"]
    web = json.loads((ROOT / "web" / "package.json").read_text())["dependencies"]
    return {"python": len(py), "web": len(web)}


def deterministic() -> dict[str, object]:
    return {
        "loc_source": lines_of_code(SOURCE),
        "loc_tests": lines_of_code(TESTS),
        "tests_python": python_test_count(),
        "tests_web": web_test_count(),
        "dependencies": dependencies(),
    }


def measured(previous: dict[str, object]) -> dict[str, object]:
    started = time.perf_counter()
    run(["uv", "run", "pytest", "-q", "--cov=rag_pr_gate", "--cov-report=json:coverage.json"], cwd=ROOT / "backend")
    py_wall = time.perf_counter() - started
    coverage = json.loads((ROOT / "backend" / "coverage.json").read_text())["totals"]["percent_covered"]
    started = time.perf_counter()
    run(["pnpm", "test"], cwd=ROOT / "web")
    web_wall = time.perf_counter() - started
    # Imported here: `python scripts/stats.py` puts scripts/ on the path, the unit tests do not.
    from image_size import human, image_bytes  # noqa: PLC0415

    image = previous.get("docker_image")
    try:
        image = human(image_bytes("rag-pr-gate-api:local"))
    except (OSError, subprocess.CalledProcessError):
        pass
    return {
        "coverage_python": round(coverage, 1),
        "wall_python_s": round(py_wall, 1),
        "wall_web_s": round(web_wall, 1),
        "docker_image": image,
    }


def fmt_loc(loc: dict[str, int]) -> str:
    return ", ".join(f"{n:,} {lang}" for lang, n in sorted(loc.items()))


def real_eval_rows(ev: dict[str, object]) -> list[tuple[str, str, str]]:
    """Rows for the eval with real models, written by the `Real-model eval` workflow."""
    m, models, cases = ev["metrics"], ev["models"], ev["cases"]
    assert isinstance(m, dict) and isinstance(models, dict) and isinstance(cases, list)
    how = (
        f"`Real-model eval` workflow: {len(cases)} cases, k={ev['k']}, chat `{models['chat']}`, "
        f"judge `{models['judge']}`, embedding `{models['embedding']}`; "
        f"commit `{str(ev['commit'])[:7]}`, {ev['date']}"
    )
    return [
        (f"Recall@{ev['k']}, real models", f"{m['recall_at_k']:.3f}", how),
        ("MRR, real models", f"{m['mrr']:.3f}", how),
        ("Citation correctness, real models", f"{m['citation_correctness']:.3f}", how),
        ("Faithfulness, real models", f"{m['faithfulness']:.3f}", how + "; LLM judge"),
    ]


def rerank_eval_rows(ev: dict[str, object]) -> list[tuple[str, str, str]]:
    """Rows for the eval with the model reranker on, written by `make bench`."""
    m, cases = ev["metrics"], ev["cases"]
    assert isinstance(m, dict) and isinstance(cases, list)
    how = (
        f"`make bench`: `gate eval --rerank model`, {len(cases)} cases, k={ev['k']}, "
        f"provider `{ev['provider']}`; commit `{str(ev['commit'])[:7]}`"
    )
    return [
        (f"Recall@{ev['k']}, model reranker", f"{m['recall_at_k']:.3f}", how),
        ("MRR, model reranker", f"{m['mrr']:.3f}", how),
        ("Citation correctness, model reranker", f"{m['citation_correctness']:.3f}", how),
    ]


def render(stats: dict[str, object]) -> str:
    bench = json.loads(BENCH.read_text())
    ev = json.loads(EVAL.read_text())
    m = ev["metrics"]
    deps = stats["dependencies"]
    assert isinstance(deps, dict)
    hr, li = bench["retrievers"]["handrolled"], bench["retrievers"]["llamaindex"]
    how_bench = (
        f"`make bench`: {bench['runs']} runs after {bench['warmup']} warm-up, fake embedder with a fixed "
        f"{bench['fake_embedding_delay_ms']:g} ms delay, {bench['chunks']} chunks, k={bench['k']}; "
        f"{bench['machine']}, commit `{bench['commit'][:7]}`, {bench['date']}"
    )
    how_eval = (
        f"`make bench`: {len(ev['cases'])} cases, k={ev['k']}, provider `{ev['provider']}`, "
        f"{ev['chunker']} chunker; commit `{ev['commit'][:7]}`"
    )
    rows = [
        ("Source lines", fmt_loc(stats["loc_source"]), "`scc` over backend/src, web/app, web/components, web/lib, deploy/api/src"),  # type: ignore[arg-type]
        ("Test lines", fmt_loc(stats["loc_tests"]), "`scc` over backend/tests, backend/trail, web/tests"),  # type: ignore[arg-type]
        ("Tests", f"{stats['tests_python']} Python, {stats['tests_web']} web", "`pytest --collect-only`, `it(` in web/tests"),
        ("Line coverage (Python)", f"{stats['coverage_python']}%", "`pytest --cov` in `make stats`"),
        ("Test suite wall time", f"{stats['wall_python_s']} s Python, {stats['wall_web_s']} s web", "`make stats`, same machine as the benchmark"),
        ("Direct runtime dependencies", f"{deps['python']} Python, {deps['web']} web", "`backend/pyproject.toml`, `web/package.json`"),
        ("API Docker image", str(stats["docker_image"]), "uncompressed layer sizes from `docker history` of `rag-pr-gate-api:local` (`make image`)"),
        ("Recall@5", f"{m['recall_at_k']:.3f}", how_eval),
        ("MRR", f"{m['mrr']:.3f}", how_eval),
        ("Citation correctness", f"{m['citation_correctness']:.3f}", how_eval),
        ("Eval duration", f"{ev['duration_s']:.1f} s", how_eval),
        ("Retrieval latency, hand-rolled", f"p50 {hr['total']['p50_ms']:.2f} ms, p95 {hr['total']['p95_ms']:.2f} ms", how_bench),
        ("Retrieval overhead, hand-rolled", f"p50 {hr['overhead']['p50_ms']:.2f} ms, p95 {hr['overhead']['p95_ms']:.2f} ms", "latency minus the fixed embedding delay"),
        ("Retrieval latency, LlamaIndex", f"p50 {li['total']['p50_ms']:.2f} ms, p95 {li['total']['p95_ms']:.2f} ms", how_bench),
        ("Retrieval overhead, LlamaIndex", f"p50 {li['overhead']['p50_ms']:.2f} ms, p95 {li['overhead']['p95_ms']:.2f} ms", "latency minus the fixed embedding delay"),
    ]
    if EVAL_RERANK.exists():
        rows += rerank_eval_rows(json.loads(EVAL_RERANK.read_text()))
    if EVAL_REAL.exists():
        rows += real_eval_rows(json.loads(EVAL_REAL.read_text()))
    lines = ["| Metric | Value | How it was measured |", "|---|---|---|"]
    lines += [f"| {a} | {b} | {c} |" for a, b, c in rows]
    lines.append("")
    lines.append("Raw results: [`bench/results/`](bench/results/), [`stats/stats.json`](stats/stats.json). Regenerate with `make bench stats`.")
    return "\n".join(lines)


def splice(readme: str, table: str) -> str:
    pattern = re.compile(re.escape(START) + r".*?" + re.escape(END), re.DOTALL)
    if not pattern.search(readme):
        raise SystemExit("README has no STATS markers")
    return pattern.sub(f"{START}\n{table}\n{END}", readme)


def main() -> int:
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true")
    mode.add_argument("--render", action="store_true")
    mode.add_argument("--check", action="store_true")
    args = parser.parse_args()
    previous = json.loads(STATS.read_text()) if STATS.exists() else {}
    if args.render:
        README.write_text(splice(README.read_text(), render(previous)))
        print("re-rendered the README table from the committed results")
        return 0
    stats = {**previous, **deterministic()}
    if args.write:
        stats |= measured(previous)
        STATS.parent.mkdir(exist_ok=True)
        STATS.write_text(json.dumps(stats, indent=2, sort_keys=True) + "\n")
        README.write_text(splice(README.read_text(), render(stats)))
        print("wrote stats/stats.json and README table")
        return 0
    stale = [k for k in deterministic() if previous.get(k) != stats[k]]
    expected = splice(README.read_text(), render(stats))
    if stale or expected != README.read_text():
        print(f"README numbers are out of date (changed: {stale or 'table'}). Run `make stats`.")
        for key in stale:  # as CI annotations, so the values show without scc installed
            print(f"::error title=stats {key}::{json.dumps(stats[key], sort_keys=True)}")
        return 1
    print("README numbers match")
    return 0


if __name__ == "__main__":
    sys.exit(main())
