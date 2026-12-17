"""The dashboard check sends every panel query as Grafana would and spots empty results."""

import importlib.util
import json
from pathlib import Path
from types import ModuleType
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
DASHBOARD = ROOT / "ops" / "grafana" / "dashboards" / "gatekeeper.json"


def _module() -> ModuleType:
    path = ROOT / "scripts" / "check_dashboard.py"
    spec = importlib.util.spec_from_file_location("check_dashboard", path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _frame(time: list[Any], values: list[Any], value_type: str = "number") -> dict[str, Any]:
    return {
        "schema": {"fields": [{"name": "Time", "type": "time"}, {"name": "v", "type": value_type}]},
        "data": {"values": [time, values]},
    }


def test_every_target_of_the_committed_dashboard_is_checked() -> None:
    module = _module()
    dashboard = module.Dashboard.model_validate_json(DASHBOARD.read_text())
    queries = module.panel_queries(dashboard)
    expected = sum(len(p["targets"]) for p in json.loads(DASHBOARD.read_text())["panels"])
    assert len(queries) == expected
    assert {q.datasource.type for q in queries} == {"prometheus", "loki", "tempo"}


def test_request_body_keeps_datasource_specific_fields() -> None:
    module = _module()
    dashboard = module.Dashboard.model_validate(
        {
            "title": "t",
            "panels": [
                {
                    "title": "Traces",
                    "datasource": {"type": "tempo", "uid": "tempo"},
                    "targets": [{"refId": "A", "queryType": "traceql", "query": "{}", "limit": 5}],
                }
            ],
        }
    )
    (query,) = module.panel_queries(dashboard)
    body = module.request_body(query, "now-15m")
    sent = body["queries"][0]
    assert body["from"] == "now-15m"
    assert sent["refId"] == "A"
    assert sent["queryType"] == "traceql"
    assert sent["limit"] == 5
    assert sent["datasource"] == {"type": "tempo", "uid": "tempo"}


def test_panels_without_a_datasource_are_skipped() -> None:
    module = _module()
    dashboard = module.Dashboard.model_validate(
        {"title": "t", "panels": [{"title": "Notes", "targets": []}]}
    )
    assert module.panel_queries(dashboard) == []


def test_a_series_with_values_has_data() -> None:
    response = {"results": {"A": {"frames": [_frame([1, 2], [None, 0.4])]}}}
    assert _module().has_data(response, "A")


def test_only_time_or_null_values_is_no_data() -> None:
    # histogram_quantile over a counter that never grew comes back as NaN, sent as null.
    response = {"results": {"A": {"frames": [_frame([1, 2], [None, None])]}}}
    assert not _module().has_data(response, "A")


def test_no_frames_an_error_or_another_ref_id_is_no_data() -> None:
    module = _module()
    assert not module.has_data({"results": {"A": {"frames": []}}}, "A")
    assert not module.has_data({"results": {"B": {"frames": [_frame([1], [3])]}}}, "A")
    errored = {"results": {"A": {"error": "parse error", "frames": [_frame([1], [3])]}}}
    assert not module.has_data(errored, "A")
    assert module.error_of(errored, "A") == "parse error"
    assert module.error_of({"results": {}}, "A") == "no data"


def test_log_lines_count_as_data() -> None:
    response = {"results": {"A": {"frames": [_frame([1], ["eval line"], value_type="string")]}}}
    assert _module().has_data(response, "A")
