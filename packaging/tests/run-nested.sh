#!/bin/sh
# Start an invisible KWin with two virtual 1920x1080 outputs and XWayland,
# run nested.sh (or $INNER) inside it and print the self test ($OUT).
# Everything runs on a private D-Bus; services it activated (desktop portals)
# are ended afterwards, they would otherwise outlive the test.
T=$(cd "$(dirname "$0")" && pwd)
export OUT=${OUT:-/tmp/poebar-nested.txt} INNER=${INNER:-$T/nested.sh}
rm -f "$OUT" "$OUT.fake"
dbus-run-session -- sh -c '
	kwin_wayland --virtual --xwayland --output-count 2 --width 1920 --height 1080 \
		--socket wayland-poebar-test --exit-with-session "$INNER" > "$OUT.kwin" 2>&1
	for p in $(pgrep -u "$(id -u)" .); do
		[ "$p" = "$$" ] && continue
		{ tr "\0" "\n" < /proc/$p/environ; } 2>/dev/null \
			| grep -qx "DBUS_SESSION_BUS_ADDRESS=$DBUS_SESSION_BUS_ADDRESS" && kill "$p" 2>/dev/null
	done
	exit 0' 2>> "$OUT.kwin"
cat "$OUT"
