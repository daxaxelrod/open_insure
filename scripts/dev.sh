#!/usr/bin/env bash
# Run Django (:8000) and Vite (:3000) together; Ctrl-C (or either one dying)
# stops both. Used by `make dev`.
set -u
cd "$(dirname "$0")/.."

pipenv run python manage.py runserver "${BACKEND_ADDR:-127.0.0.1:8000}" &
backend=$!
(cd frontend && exec npm start) &
frontend=$!

# Kill a process and all of its descendants (runserver's autoreloader child,
# npm's vite child, ...), children first.
killtree() {
    local child
    for child in $(pgrep -P "$1" 2>/dev/null); do
        killtree "$child"
    done
    kill -TERM "$1" 2>/dev/null
}

stop() {
    trap - INT TERM EXIT
    echo
    echo "Stopping backend and frontend..."
    killtree "$backend"
    killtree "$frontend"
    wait 2>/dev/null
}
trap stop EXIT
trap 'stop; exit 130' INT TERM

echo "backend  -> http://localhost:8000  (admin: /admin)"
echo "frontend -> http://localhost:3000"

while kill -0 "$backend" 2>/dev/null && kill -0 "$frontend" 2>/dev/null; do
    sleep 1
done
echo "One of the servers exited."
