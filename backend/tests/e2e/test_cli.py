"""The gate end to end: eval at two configurations, compare, and the exit code."""

import json
from pathlib import Path

import pytest

from rag_pr_gate.cli.main import main, provenance
from rag_pr_gate.config import Settings

ROOT = Path(__file__).resolve().parents[3]


def _cases(tmp: Path, n: int) -> Path:
    lines = (ROOT / "evals" / "cases.jsonl").read_text().splitlines()[:n]
    path = tmp / "cases.jsonl"
    path.write_text("\n".join(lines) + "\n")
    return path


def test_eval_writes_a_report(tmp_path: Path) -> None:
    out = tmp_path / "head.json"
    assert main(["eval", "--cases", str(_cases(tmp_path, 4)), "--out", str(out)]) == 0
    report = json.loads(out.read_text())
    assert report["schema_version"] == "1"
    assert set(report["metrics"]) == {"recall_at_k", "mrr", "citation_correctness", "faithfulness"}
    assert len(report["cases"]) == 4


def test_eval_is_deterministic(tmp_path: Path) -> None:
    cases = _cases(tmp_path, 4)
    a, b = tmp_path / "a.json", tmp_path / "b.json"
    main(["eval", "--cases", str(cases), "--out", str(a)])
    main(["eval", "--cases", str(cases), "--out", str(b)])
    assert json.loads(a.read_text())["cases"] == json.loads(b.read_text())["cases"]


def test_compare_comment_shows_an_interval_per_metric(tmp_path: Path) -> None:
    cases = _cases(tmp_path, 8)
    base, head, comment = tmp_path / "b.json", tmp_path / "h.json", tmp_path / "c.md"
    main(["eval", "--cases", str(cases), "--out", str(base)])
    main(["eval", "--cases", str(cases), "--out", str(head), "--top-k", "1"])
    main(["compare", "--base", str(base), "--head", str(head), "--markdown", str(comment)])
    lines = comment.read_text().splitlines()
    header = lines.index("| Metric | main | this PR | Δ | 95% CI |")
    rows = lines[header + 2 : header + 6]
    assert all(row.startswith("| ") for row in rows)
    assert all(row.rstrip(" |").split("| ")[-1].startswith("[") for row in rows)
    assert "over 8 cases" in comment.read_text()


def test_compare_comment_lists_changed_cases_with_questions(tmp_path: Path) -> None:
    cases = _cases(tmp_path, 8)
    base, head, comment = tmp_path / "b.json", tmp_path / "h.json", tmp_path / "c.md"
    main(["eval", "--cases", str(cases), "--out", str(base)])
    main(["eval", "--cases", str(cases), "--out", str(head), "--top-k", "1"])
    argv = ["compare", "--base", str(base), "--head", str(head), "--markdown", str(comment)]
    main([*argv, "--cases", str(cases)])
    text = comment.read_text()
    by_id = {c["case_id"]: c for c in json.loads(base.read_text())["cases"]}
    moved = [cid for cid, c in by_id.items() if c["reciprocal_rank"] < 1.0]
    assert moved, "with k=1 some evidence must fall out of the top k"
    questions = {
        json.loads(line)["id"]: json.loads(line)["question"]
        for line in cases.read_text().splitlines()
    }
    for cid in moved:
        assert f"| `{cid}` worse | {questions[cid]} |" in text
    assert "→ not in top 1" in text


def test_compare_fails_when_a_metric_drops(tmp_path: Path) -> None:
    def report(path: Path, recall: float) -> Path:
        metrics = {
            "recall_at_k": recall,
            "mrr": 0.5,
            "citation_correctness": 0.5,
            "faithfulness": 0.5,
        }
        path.write_text(
            json.dumps(
                {
                    "schema_version": "1",
                    "retriever": "r",
                    "k": 5,
                    "metrics": metrics,
                    "duration_s": 1.0,
                    "cases": [],
                }
            )
        )
        return path

    base, good, bad = (
        report(tmp_path / "b.json", 0.8),
        report(tmp_path / "g.json", 0.8),
        report(tmp_path / "x.json", 0.5),
    )
    comment = tmp_path / "c.md"
    assert (
        main(["compare", "--base", str(base), "--head", str(good), "--markdown", str(comment)]) == 0
    )
    assert "Retrieval gate passed" in comment.read_text()
    assert main(["compare", "--base", str(base), "--head", str(bad)]) == 1
    assert main(["compare", "--base", str(tmp_path / "missing.json"), "--head", str(bad)]) == 0


def test_bench_reports_percentiles_for_both_retrievers(tmp_path: Path) -> None:
    out = tmp_path / "bench.json"
    assert (
        main(["bench", "--out", str(out), "--runs", "30", "--warmup", "2", "--fake-delay-ms", "1"])
        == 0
    )
    data = json.loads(out.read_text())
    assert set(data["retrievers"]) == {"handrolled", "llamaindex"}
    total = data["retrievers"]["handrolled"]["total"]
    assert data["runs"] == 30
    assert total["p50_ms"] <= total["p95_ms"]
    assert total["p50_ms"] >= 1.0


def test_provenance_names_the_models_only_for_real_providers() -> None:
    fake = provenance(Settings(provider="fake"))
    assert fake["provider"] == "fake"
    assert "models" not in fake
    real = provenance(
        Settings(provider="openai", chat_model="c", judge_model="j", embedding_model="e")
    )
    assert real["models"] == {"chat": "c", "judge": "j", "embedding": "e"}
    assert isinstance(real["date"], str)


def test_eval_stops_with_a_clear_message_when_the_budget_is_used_up(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("GATE_PROVIDER", "openai")
    monkeypatch.setenv("GATE_LLM_API_KEY", "not-used")
    monkeypatch.setenv("GATE_MONTHLY_BUDGET_USD", "0")
    out = tmp_path / "head.json"
    assert main(["eval", "--cases", str(_cases(tmp_path, 1)), "--out", str(out)]) == 3
    assert "monthly budget" in capsys.readouterr().err
    assert not out.exists()
