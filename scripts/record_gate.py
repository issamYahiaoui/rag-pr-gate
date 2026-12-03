"""Record a pull request's gate runs as JSON for the web UI's /gate page.

Each run is a report of the pull request's head at that point, its Actions run id, and a
one-line summary of what the pull request changed by then.

The page shows the gate failing and then passing on a real pull request. It cannot run the
eval live, so it renders this file, and says so. The numbers come from `gate eval` reports
(deterministic on the offline fakes) compared with the gate's own `compare`, never typed.

Reproduce the committed file for pull request #2 (base ca90bdb, failing head 7b01fbb,
passing head d2e60b0): run `gate eval --out <sha>.json` in a worktree of each commit, then

  uv run --project backend python scripts/record_gate.py \\
    --pr 2 --title "Narrow the fusion candidate pool, then restore it" --date 2026-12-02 \\
    --base ca90bdb.json \\
    --run 7b01fbb.json 46829969010 "Narrowed the fusion candidate pool from 20 to 15." \\
    --run d2e60b0.json 46830832727 "Restored the pool of 20 and named the default once." \\
    --out web/lib/recorded/pr-gate.json
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from rag_pr_gate.domain.gate import LABELS, compare

ROOT = Path(__file__).resolve().parents[1]
REPO = "https://github.com/issamYahiaoui/rag-pr-gate"


def per_case(report: dict[str, Any]) -> dict[str, float]:
    return {c["case_id"]: c["recall_at_k"] for c in report["cases"]}


def load_questions(path: Path) -> dict[str, dict[str, str]]:
    cases = (json.loads(line) for line in path.read_text().splitlines() if line.strip())
    return {c["id"]: {"question": c["question"], "doc_id": c["doc_id"]} for c in cases}


def record_run(
    *,
    base: dict[str, Any],
    head: dict[str, Any],
    run_id: str,
    summary: str,
    threshold: float,
    questions: dict[str, dict[str, str]],
) -> dict[str, Any]:
    result = compare(base["metrics"], head["metrics"], threshold, per_case(base), per_case(head))
    return {
        "commit": head["commit"],
        "summary": summary,
        "run_url": f"{REPO}/actions/runs/{run_id}",
        "passed": result.passed,
        "metrics": [
            {
                "metric": d.metric,
                "label": LABELS[d.metric],
                "base": d.base,
                "head": d.head,
                "delta": d.delta,
                "failed": d.failed,
            }
            for d in result.deltas
        ],
        "changed_cases": [
            {"id": cid, "change": change, **questions[cid]} for cid, change in result.changed_cases
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--pr", type=int, required=True)
    parser.add_argument("--title", required=True)
    parser.add_argument("--date", required=True)
    parser.add_argument("--base", type=Path, required=True)
    parser.add_argument(
        "--run", nargs=3, action="append", required=True, metavar=("REPORT", "RUN_ID", "SUMMARY")
    )
    parser.add_argument("--threshold", type=float, default=0.02)
    parser.add_argument("--cases", type=Path, default=ROOT / "evals" / "cases.jsonl")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    base = json.loads(args.base.read_text())
    questions = load_questions(args.cases)
    runs = [
        record_run(
            base=base,
            head=json.loads(Path(report).read_text()),
            run_id=run_id,
            summary=summary,
            threshold=args.threshold,
            questions=questions,
        )
        for report, run_id, summary in args.run
    ]
    data = {
        "pull_request": {"number": args.pr, "title": args.title, "url": f"{REPO}/pull/{args.pr}"},
        "recorded_on": args.date,
        "eval": {
            "cases": len(base["cases"]),
            "k": base["k"],
            "provider": base.get("provider", "fake"),
            "retriever": base["retriever"],
            "threshold": args.threshold,
            "base_commit": base["commit"],
        },
        "runs": runs,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    print(f"wrote {args.out}: " + ", ".join("passed" if r["passed"] else "failed" for r in runs))


if __name__ == "__main__":
    main()
