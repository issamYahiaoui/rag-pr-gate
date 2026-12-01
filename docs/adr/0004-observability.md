# 4. OpenTelemetry GenAI conventions pinned to v0.1.0

Status: accepted

## Context

Standards 4.7 require OpenTelemetry with the GenAI semantic conventions from
`open-telemetry/semantic-conventions-genai`, pinned and recorded, and they forbid hand-writing
spans an SDK can produce.

## Decision

- Pinned version: **semantic-conventions-genai v0.1.0**, recorded as the resource attribute
  `gen_ai.semconv.version` and in `adapters/telemetry.py` (`SEMCONV_GENAI_VERSION`).
- Pydantic AI produces `invoke_agent {agent}`, `chat {model}` and `execute_tool {tool}` spans and
  the token and duration metrics (`Agent.instrument_all`, `include_content=False`).
- Hand-written: a `retrieve {retriever}` span and `gatekeeper.retrieval.duration` histogram
  (no SDK produces them), `gen_ai.server.time_to_first_token` on the chat stream, and one
  `gen_ai.evaluation.result` event per metric per eval run, carrying `vcs.ref.head.revision`.
- Logs are JSON lines with `trace_id` and `span_id`.
- Telemetry is on only when `OTEL_EXPORTER_OTLP_ENDPOINT` is set and its host resolves. Compose
  points it at `lgtm`, which exists only under `--profile obs`.

## Consequences

The dashboard in `ops/grafana/dashboards/gatekeeper.json` uses only these names. Upgrading the
conventions means changing the pin here and checking the dashboard queries.
