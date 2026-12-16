#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "$0")" && pwd)"
cd "$SCRIPT_DIR/../src"

PROFILE_FILE="${PROFILE_FILE:-startup.prof}"
APP_PID=""

cleanup() {
  if [[ -n "$APP_PID" ]] && kill -0 "$APP_PID" 2>/dev/null; then
    kill -INT "$APP_PID" || echo "Could not interrupt the profiled app (PID $APP_PID)." >&2
    wait "$APP_PID" || echo "The profiled app did not exit cleanly." >&2
  fi
}
trap cleanup EXIT

time {
  python -m cProfile -o "$PROFILE_FILE" thermo_ui_app.py &
  APP_PID=$!
  deadline=$((SECONDS + 30))

  until curl --fail --silent --show-error --max-time 1 \
    http://127.0.0.1:8080/ >/dev/null 2>&1; do
    if ! kill -0 "$APP_PID" 2>/dev/null; then
      if wait "$APP_PID"; then
        echo "The profiled app exited before becoming ready." >&2
        exit 1
      else
        status=$?
        echo "The profiled app exited before becoming ready (status $status)." >&2
        exit "$status"
      fi
    fi

    if (( SECONDS >= deadline )); then
      echo "Timed out waiting for the profiled app at http://127.0.0.1:8080/." >&2
      exit 1
    fi
    sleep 0.1
  done

  kill -INT "$APP_PID"
  wait "$APP_PID"
  APP_PID=""
}

if [[ ! -s "$PROFILE_FILE" ]]; then
  echo "The profile was not written to $PROFILE_FILE." >&2
  exit 1
fi

echo "Startup profile written to $PROFILE_FILE"
