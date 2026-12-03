#!/usr/bin/env bash
# Production build of the frontend pointed at the e2e backend, served with
# `vite preview` (closer to what ships than the dev server). Output goes to
# e2e/.tmp/build so frontend/build is left alone.
set -euo pipefail
cd "$(dirname "$0")/../frontend"
OUT="$PWD/../e2e/.tmp/build"

# Real env vars beat frontend/.env in Vite.
export REACT_APP_BACKEND_URL="http://localhost:${E2E_BACKEND_PORT:-8001}"
export REACT_APP_G_TAG_ID="${REACT_APP_G_TAG_ID:-}"
npx vite build --outDir "$OUT" --emptyOutDir --logLevel warn
exec npx vite preview --outDir "$OUT" --port "${E2E_FRONTEND_PORT:-3001}" --strictPort
