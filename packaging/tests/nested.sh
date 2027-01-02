#!/bin/sh
# Runs inside a nested, invisible KWin (see run-nested.sh): starts the fake game
# on the second output and the prototype self test.
# PROTO: command to start the prototype (default: from source in the build root)
T=$(dirname "$0")
"$T"/inroot.sh python3 /src/packaging/tests/fake-game.py 2100 100 1280 720 20 > "$OUT.fake" 2>&1 &
sleep 2
PID=$(awk '/FAKEGAME/{print $2}' "$OUT.fake")
# the fake game runs in its own pid namespace: pass the pid it wrote to _NET_WM_PID
${PROTO:-"$T"/inroot.sh python3 /src/packaging/prototype/poe-bar-proto} \
	--game-pid "$PID" --selftest 4 --probe $PROTO_ARGS > "$OUT" 2>&1
