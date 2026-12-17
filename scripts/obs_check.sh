#!/usr/bin/env bash
# Bring up the stack with the `obs` profile, send chat and retrieval traffic and one eval run,
# then check that every query of the Grafana dashboard returns data. Used by CI and `make obs-check`.
# Leaves the stack running; `docker compose --profile obs down` stops it.
set -euo pipefail
cd "$(dirname "$0")/.."
api=http://localhost:8000
grafana=http://localhost:3001

wait_for() { # name, url
  for _ in $(seq 1 90); do curl -fsS -o /dev/null "$2" 2>/dev/null && { echo "up   $1"; return; }; sleep 2; done
  echo "FAIL $1 did not come up at $2"; docker compose --profile obs logs --tail 50; exit 1
}

chat() { # question
  curl -fsS -o /dev/null -X POST "$api/api/chat" -H 'content-type: application/json' \
    -d "{\"trigger\":\"submit-message\",\"id\":\"obs\",\"messages\":[{\"id\":\"m1\",\"role\":\"user\",\"parts\":[{\"type\":\"text\",\"text\":\"$1\"}]}]}"
}

# Metrics every 5 s instead of every minute, so rates have several samples within a minute.
export OTEL_METRIC_EXPORT_INTERVAL=5000
docker compose --profile obs up -d --build qdrant lgtm api
wait_for grafana "$grafana/api/health"
wait_for api "$api/health"

# Traffic in rounds a few export intervals apart, so every counter and histogram grows
# between samples and the dashboard's rate() queries see an increase.
for round in 1 2 3; do
  for question in "How do I enable HTTP/2?" "What is the default timeout?" "How do I use a proxy?"; do
    chat "$question"
    curl -fsS -o /dev/null -X POST "$api/api/retrieve" -H 'content-type: application/json' \
      -d "{\"query\":\"$question\",\"k\":5}"
  done
  echo "sent traffic round $round"
  sleep 12
done

# One eval run inside the API container, which exports its results to the same collector.
docker compose --profile obs exec -T -e GITHUB_SHA="${GITHUB_SHA:-local}" api \
  gate eval --out /tmp/eval.json

uv run --project backend python scripts/check_dashboard.py --grafana "$grafana" \
  --dashboard ops/grafana/dashboards/gatekeeper.json --timeout "${OBS_CHECK_TIMEOUT_S:-180}"
