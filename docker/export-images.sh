#!/usr/bin/env bash
# Optional offline cache for an existing source checkout.
set -euo pipefail
cd "$(dirname "$0")/.."
set -C
docker compose build app
mkdir -p dist
output="dist/tips-app-sqlite-$(date +%Y%m%d-%H%M%S).tar.gz"
docker save tips-app:sqlite | gzip -1 > "$output"
printf 'Image only, without data or configuration: %s\n' "$output"
