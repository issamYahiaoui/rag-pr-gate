#!/usr/bin/env bash
# Smoke-test a deployed Gatekeeper: health, a retrieval, a streamed chat answer with a
# citation, the playground page, the recorded gate view, and that ingestion is off. Fails loudly on the first broken check.
set -euo pipefail
api="${1:?api url}"; web="${2:?web url}"

expect() { # name, needle, curl args...
  local name="$1" needle="$2"; shift 2
  local out
  out="$(curl -fsS --max-time 60 "$@")" || { echo "FAIL $name: request failed"; exit 1; }
  grep -qF -- "$needle" <<<"$out" || { echo "FAIL $name: missing $needle"; exit 1; }
  echo "ok   $name"
}

expect health '"status":"ok"' "$api/health"
expect retrieve '"chunk_id"' -X POST "$api/api/retrieve" -H 'content-type: application/json' \
  -d '{"query":"default timeout","k":3}'
expect chat-citation '[1]' -N -X POST "$api/api/chat" -H 'content-type: application/json' \
  -d '{"trigger":"submit-message","id":"smoke","messages":[{"id":"m1","role":"user","parts":[{"type":"text","text":"How do I enable HTTP/2?"}]}]}'
expect playground 'What is the default timeout?' "$web"
expect gate-view 'Recorded, not live.' "$web/gate"
status="$(curl -s -o /dev/null -w '%{http_code}' --max-time 30 -X POST "$api/api/ingest" \
  -H 'content-type: application/json' -d '{"url":"https://example.com/"}')"
[ "$status" = 403 ] || { echo "FAIL ingest-off: HTTP $status, expected 403"; exit 1; }
echo "ok   ingest-off"
echo "smoke test passed: $api $web"
