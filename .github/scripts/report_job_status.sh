#!/usr/bin/env bash
# Best-effort status callback to the Storyforge control plane (Cloudflare Worker).
#
#   POST ${WORKER_URL}/api/jobs/${JOB_ID}/status  {"status": "...", ...}
#
# This script ALWAYS exits 0: a failed callback must never fail the render job.
# Tolerated (and explicitly not treated as an error):
#   - 401  API_AUTH_TOKEN not configured or mismatched on the Worker
#   - 404  job id not present in the Worker's KV/in-memory store
#   - 000  network/DNS/TLS failure reaching the Worker
#   - any other non-2xx response (logged, not fatal)
#
# Required env: WORKER_URL, JOB_ID, STATUS
# Optional env: API_AUTH_TOKEN, RUN_ID, RUN_URL, PLAN_PATH, QA_PASSED,
#               OUTPUT_VIDEO, ARTIFACT_NAME, WORKFLOW_NAME, ERROR_MESSAGE
set -u

if [ -z "${WORKER_URL:-}" ]; then
  echo "[status-callback] WORKER_URL not set; skipping status callback"
  exit 0
fi
if [ -z "${JOB_ID:-}" ]; then
  echo "[status-callback] JOB_ID not set; skipping status callback"
  exit 0
fi
if [ -z "${STATUS:-}" ]; then
  echo "[status-callback] STATUS not set; skipping status callback"
  exit 0
fi

URL="${WORKER_URL%/}/api/jobs/${JOB_ID}/status"

PAYLOAD="$(STATUS="$STATUS" python3 - <<'PY'
import json
import os


def clean(mapping):
    return {k: v for k, v in mapping.items() if v not in (None, "")}


payload = {"status": os.environ.get("STATUS", "")}
github = clean({
    "run_id": int(os.environ["RUN_ID"]) if str(os.environ.get("RUN_ID", "")).isdigit() else None,
    "run_url": os.environ.get("RUN_URL", ""),
})
if github:
    payload["github"] = github
metadata = clean({
    "source": "github-actions",
    "workflow": os.environ.get("WORKFLOW_NAME", ""),
    "artifact": os.environ.get("ARTIFACT_NAME", ""),
    "plan_path": os.environ.get("PLAN_PATH", ""),
    "output_video": os.environ.get("OUTPUT_VIDEO", ""),
    "qa_passed": os.environ.get("QA_PASSED", ""),
})
if metadata:
    payload["metadata"] = metadata
if os.environ.get("ERROR_MESSAGE"):
    payload["error"] = os.environ["ERROR_MESSAGE"]
print(json.dumps(payload))
PY
)"

if [ -z "$PAYLOAD" ]; then
  # python3 unavailable -> still report the status truthfully with a minimal body
  PAYLOAD=$(printf '{"status":"%s"}' "$STATUS")
fi

CURL_ARGS=(-sS -X POST "$URL" -H "Content-Type: application/json" --data "$PAYLOAD" -o /tmp/status_callback_body.txt -w "%{http_code}")
if [ -n "${API_AUTH_TOKEN:-}" ]; then
  CURL_ARGS+=(-H "Authorization: Bearer ${API_AUTH_TOKEN}")
fi

HTTP_CODE="$(curl "${CURL_ARGS[@]}" 2>/tmp/status_callback_err.txt || true)"
case "$HTTP_CODE" in
  2??)
    echo "[status-callback] accepted: status=$STATUS job=$JOB_ID (HTTP $HTTP_CODE)"
    ;;
  401)
    echo "[status-callback] HTTP 401 for job=$JOB_ID - auth token missing/mismatched; tolerated"
    ;;
  404)
    echo "[status-callback] HTTP 404 for job=$JOB_ID - job not found in Worker storage; tolerated"
    ;;
  "" | 000)
    echo "[status-callback] network error reaching ${WORKER_URL}; tolerated"
    ;;
  *)
    echo "[status-callback] unexpected HTTP $HTTP_CODE for job=$JOB_ID; tolerated (best-effort)"
    ;;
esac

exit 0
