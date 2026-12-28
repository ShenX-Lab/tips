#!/usr/bin/env bash
# Read-only HTTP smoke test for a running deployment.
set -euo pipefail
base=${1:-http://127.0.0.1:8080}
base=${base%/}
curl -fsS --max-time 15 "$base/" -o /dev/null -w 'Homepage %{http_code}\n'
curl -fsS --max-time 15 "$base/tips_api/get_server_load/"
printf '\n'
curl -fsS --max-time 120 -X POST "$base/tips_api/get_orders/"
printf '\n'
curl -fsS --max-time 15 "$base/tips_api/stats/visits/"
printf '\n'
