#!/bin/sh
# Runs inside a nested, invisible KWin (see run-nested.sh): a fake game window on
# the second output, then the bar in the AppImage edition with its self test.
# BAR: command that starts the bar (default: the source checkout in the build root)
T=$(dirname "$0")
"$T"/inroot.sh python3 /src/packaging/tests/fake-game.py 2100 100 1280 720 25 > "$OUT.fake" 2>&1 &
sleep 2
PID=$(awk '/FAKEGAME/{print $2}' "$OUT.fake")
POEBAR_DEMO_PID="$PID" POEBAR_SELFTEST="${SELFTEST:-8}" \
	${BAR:-"$T"/inroot.sh python3 /src/poe-bar} --edition appimage --demo "${GAME:-poe1}" $BAR_ARGS > "$OUT" 2>&1
