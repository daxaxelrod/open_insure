#!/usr/bin/env bash
# Post-deploy smoke check: wait until each URL answers HTTP 200.
#
#   scripts/smoke-check.sh https://api.example.com/admin/login/ https://example.com/
#
# Retries cover the window where CapRover is still pulling the image and the
# backend container is running migrations (boot.sh). Tunable via env:
#   SMOKE_ATTEMPTS (default 30), SMOKE_INTERVAL seconds (default 10).
set -euo pipefail

attempts="${SMOKE_ATTEMPTS:-30}"
interval="${SMOKE_INTERVAL:-10}"

if [ "$#" -eq 0 ]; then
    echo "usage: $0 URL [URL...]" >&2
    exit 2
fi

for url in "$@"; do
    for ((i = 1; i <= attempts; i++)); do
        status="$(curl --silent --output /dev/null --write-out '%{http_code}' \
            --max-time 10 --location "$url" || true)"
        if [ "$status" = "200" ]; then
            echo "OK   ${url} (attempt ${i})"
            continue 2
        fi
        echo "wait ${url} -> HTTP ${status:-none} (attempt ${i}/${attempts})"
        sleep "$interval"
    done
    echo "::error::Smoke check failed: ${url} did not return HTTP 200 after ${attempts} attempts"
    exit 1
done
