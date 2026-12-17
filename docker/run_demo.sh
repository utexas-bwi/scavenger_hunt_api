#!/bin/bash
# Headless demo: mock website + scavenger_hunt_node + robot-side client.
# Outputs go to $SCAV_DEMO_DIR (default: a fresh mktemp directory).
set -u
DOCKER_DIR="$(cd "$(dirname "$0")" && pwd)"
WORK="${SCAV_DEMO_DIR:-$(mktemp -d)}"
PORT="${SCAV_MOCK_PORT:-8765}"
export SCAV_WORK="$WORK" SCAV_STORE="$WORK/website"
mkdir -p "$SCAV_STORE" "$WORK/scratch"
echo "[demo] work dir: $WORK"

python3 "$DOCKER_DIR/mock_server.py" --port "$PORT" --store "$SCAV_STORE" &
MOCK_PID=$!
roslaunch "$DOCKER_DIR/demo.launch" domain:="http://127.0.0.1:$PORT" scratch_path:="$WORK/scratch" &
LAUNCH_PID=$!

python3 "$DOCKER_DIR/demo_client.py"
RC=$?

kill -INT "$LAUNCH_PID" 2>/dev/null
wait "$LAUNCH_PID" 2>/dev/null
kill "$MOCK_PID" 2>/dev/null
wait "$MOCK_PID" 2>/dev/null
exit "$RC"
