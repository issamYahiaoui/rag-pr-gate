# 4. OpenTelemetry GenAI conventions pinned to v0.1.0

Status: accepted

## Context

The service uses OpenTelemetry with the GenAI semantic conventions from
`open-telemetry/semantic-conventions-genai`, pinned and recorded, and avoids hand-writing
spans an SDK can produce.

## Decision

- Pinned version: **semantic-conventions-genai v0.1.0**, recorded as the resource attribute
  `gen_ai.semconv.version` and in `adapters/telemetry.py` (`SEMCONV_GENAI_VERSION`).
- Pydantic AI produces `invoke_agent {agent}`, `chat {model}` and `execute_tool {tool}` spans and
  the `gen_ai.client.token.usage` metric (`Agent.instrument_all`, `include_content=False`). It
  emits no operation duration metric, so the dashboard reads LLM call latency from the span
  metrics Tempo derives from the `chat {model}` spans.
- Hand-written: a `retrieve {retriever}` span and `gatekeeper.retrieval.duration` histogram
  (no SDK produces them), `gen_ai.server.time_to_first_token` on the chat stream, and one
  `gen_ai.evaluation.result` event per metric per eval run, carrying `vcs.ref.head.revision`.
- Logs are JSON lines with `trace_id` and `span_id`.
- Telemetry is on only when `OTEL_EXPORTER_OTLP_ENDPOINT` is set and its host resolves. Compose
  points it at `lgtm`, which exists only under `--profile obs`.

## Consequences

The dashboard in `ops/grafana/dashboards/gatekeeper.json` uses only these names. Upgrading the
conventions means changing the pin here and checking the dashboard queries. The OTLP log record's
event name does not reach Loki as a label or structured metadata, so the eval panels select
`gen_ai.evaluation.result` records by their `gen_ai_evaluation_name` attribute.

`scripts/obs_check.sh` (`make obs-check`, and the `dashboard` CI job) runs every dashboard query
against a live LGTM stack after real traffic and an eval, so a query that no longer matches what
the SDKs emit fails the build.
