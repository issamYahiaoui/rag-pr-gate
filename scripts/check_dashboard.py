"""Run every query of a Grafana dashboard against a live Grafana and fail on any that is empty.

Each panel target is sent to Grafana's `/api/ds/query` with its panel's datasource, so the
check covers Prometheus, Loki and Tempo exactly as the dashboard asks them. A query passes
when at least one returned frame holds a non-null value outside its time column. Telemetry
arrives with a delay (metric export interval, Tempo span metrics), so failing queries are
retried until `--timeout` runs out.

  uv run --project backend python scripts/check_dashboard.py \
    --grafana http://localhost:3001 --dashboard ops/grafana/dashboards/gatekeeper.json
"""

import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class Datasource(BaseModel):
    type: str
    uid: str


class Target(BaseModel):
    """A panel query. Datasource-specific fields (`expr`, `query`, ...) are kept as they are."""

    model_config = ConfigDict(extra="allow")
    ref_id: str = Field(alias="refId")


class Panel(BaseModel):
    title: str
    datasource: Datasource | None = None
    targets: list[Target] = []


class Dashboard(BaseModel):
    title: str
    panels: list[Panel]


class PanelQuery(BaseModel):
    panel: str
    datasource: Datasource
    target: Target

    @property
    def name(self) -> str:
        return f"{self.panel} [{self.target.ref_id}]"


def panel_queries(dashboard: Dashboard) -> list[PanelQuery]:
    """Every target of every panel that has a datasource, in dashboard order."""
    return [
        PanelQuery(panel=panel.title, datasource=panel.datasource, target=target)
        for panel in dashboard.panels
        if panel.datasource is not None
        for target in panel.targets
    ]


def request_body(query: PanelQuery, since: str) -> dict[str, Any]:
    """The `/api/ds/query` body Grafana's own panel would send for this target."""
    target = query.target.model_dump(by_alias=True)
    return {
        "from": since,
        "to": "now",
        "queries": [
            {
                **target,
                "datasource": query.datasource.model_dump(),
                "intervalMs": 15_000,
                "maxDataPoints": 200,
            }
        ],
    }


def has_data(response: dict[str, Any], ref_id: str) -> bool:
    """True when the result for `ref_id` has a non-null value in a column that is not time."""
    result = response.get("results", {}).get(ref_id, {})
    if result.get("error"):
        return False
    for frame in result.get("frames", []):
        fields = frame.get("schema", {}).get("fields", [])
        columns = frame.get("data", {}).get("values", [])
        for field, column in zip(fields, columns, strict=False):
            if field.get("type") != "time" and any(v is not None for v in column):
                return True
    return False


def error_of(response: dict[str, Any], ref_id: str) -> str:
    result = response.get("results", {}).get(ref_id, {})
    return str(result.get("error") or "no data")


def run_query(grafana: str, body: dict[str, Any]) -> dict[str, Any]:
    request = urllib.request.Request(
        f"{grafana.rstrip('/')}/api/ds/query",
        data=json.dumps(body).encode(),
        headers={"content-type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            payload: dict[str, Any] = json.load(response)
    except urllib.error.HTTPError as exc:  # Grafana answers a bad query with 400 and a body
        payload = json.load(exc)
    return payload


def check(grafana: str, queries: list[PanelQuery], since: str, timeout_s: float) -> list[str]:
    """Retry the empty queries until all return data or time runs out; return what failed."""
    pending = {q.name: q for q in queries}
    reasons: dict[str, str] = {}
    deadline = time.monotonic() + timeout_s
    while True:
        for name, query in list(pending.items()):
            response = run_query(grafana, request_body(query, since))
            if has_data(response, query.target.ref_id):
                print(f"ok    {name}")
                del pending[name]
            else:
                reasons[name] = error_of(response, query.target.ref_id)
        if not pending or time.monotonic() >= deadline:
            return [f"{name}: {reasons[name]}" for name in pending]
        time.sleep(5)


def main() -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n", 1)[0])
    parser.add_argument("--grafana", default="http://localhost:3001")
    parser.add_argument("--dashboard", default="ops/grafana/dashboards/gatekeeper.json")
    parser.add_argument("--since", default="now-1h", help="start of the queried time range")
    parser.add_argument("--timeout", type=float, default=180, help="seconds to keep retrying")
    args = parser.parse_args()
    dashboard = Dashboard.model_validate_json(Path(args.dashboard).read_text())
    queries = panel_queries(dashboard)
    print(f"checking {len(queries)} queries of the {dashboard.title} dashboard on {args.grafana}")
    failures = check(args.grafana, queries, args.since, args.timeout)
    for failure in failures:
        print(f"FAIL  {failure}", file=sys.stderr)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
