"""The README table generator shows real-model rows only when a real-model report exists."""

import importlib.util
import json
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).resolve().parents[3]


def _stats_module() -> ModuleType:
    spec = importlib.util.spec_from_file_location("stats_script", ROOT / "scripts" / "stats.py")
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _real_report() -> dict[str, object]:
    return {
        "k": 5,
        "commit": "abcdef0123456789",
        "date": "2026-12-02",
        "provider": "openai",
        "models": {"chat": "chat-m", "judge": "judge-m", "embedding": "embed-m"},
        "metrics": {
            "recall_at_k": 0.9,
            "mrr": 0.75,
            "citation_correctness": 0.8,
            "faithfulness": 0.95,
        },
        "cases": [{}] * 50,
    }


def test_real_eval_rows_state_the_models_commit_and_date() -> None:
    rows = _stats_module().real_eval_rows(_real_report())
    assert [r[0] for r in rows] == [
        "Recall@5, real models",
        "MRR, real models",
        "Citation correctness, real models",
        "Faithfulness, real models",
    ]
    assert [r[1] for r in rows] == ["0.900", "0.750", "0.800", "0.950"]
    how = rows[0][2]
    for part in ("50 cases", "`chat-m`", "`judge-m`", "`embed-m`", "`abcdef0`", "2026-12-02"):
        assert part in how


def test_render_adds_real_rows_only_when_the_report_exists(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    stats = _stats_module()
    committed = json.loads((ROOT / "stats" / "stats.json").read_text())
    real = tmp_path / "eval-real.json"
    monkeypatch.setattr(stats, "EVAL_REAL", real)
    assert "real models" not in stats.render(committed)
    real.write_text(json.dumps(_real_report()))
    assert "| Faithfulness, real models | 0.950 |" in stats.render(committed)
