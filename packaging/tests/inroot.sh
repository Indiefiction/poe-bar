#!/bin/sh
# Run a command inside the clean Arch build root as the current user, with
# access to the session's Wayland/X11/D-Bus sockets (for tests only).
set -e
HERE=$(cd "$(dirname "$0")/../.." && pwd)
ROOT=$HERE/build/arch/root.x86_64
# a session bus socket under /tmp (dbus-run-session) has to be visible inside
BUSBIND=""
case "${DBUS_SESSION_BUS_ADDRESS:-}" in
	unix:path=/tmp/*)
		BUSBIND=${DBUS_SESSION_BUS_ADDRESS#unix:path=}; BUSBIND=${BUSBIND%%,*};;
esac
exec bwrap --unshare-user --uid "$(id -u)" --gid "$(id -g)" --unshare-pid --die-with-parent \
	--ro-bind "$ROOT" / --dev /dev --proc /proc --tmpfs /tmp --tmpfs /run \
	--ro-bind /etc/resolv.conf /etc/resolv.conf \
	--bind "$XDG_RUNTIME_DIR" "$XDG_RUNTIME_DIR" \
	--ro-bind-try /tmp/.X11-unix /tmp/.X11-unix \
	${BUSBIND:+--bind "$BUSBIND" "$BUSBIND"} \
	--ro-bind "$HERE" /src --chdir /src \
	--clearenv --setenv HOME /tmp --setenv PATH /usr/bin --setenv LANG C.UTF-8 \
	--setenv XDG_RUNTIME_DIR "$XDG_RUNTIME_DIR" \
	--setenv WAYLAND_DISPLAY "${WAYLAND_DISPLAY:-}" --setenv DISPLAY "${DISPLAY:-}" \
	--setenv XAUTHORITY "${XAUTHORITY:-}" \
	--setenv DBUS_SESSION_BUS_ADDRESS "${DBUS_SESSION_BUS_ADDRESS:-}" \
	--setenv XDG_CURRENT_DESKTOP "${XDG_CURRENT_DESKTOP:-}" \
	${GDK_BACKEND:+--setenv GDK_BACKEND "$GDK_BACKEND"} \
	${POEBAR_DEMO_PID:+--setenv POEBAR_DEMO_PID "$POEBAR_DEMO_PID"} \
	${POEBAR_SELFTEST:+--setenv POEBAR_SELFTEST "$POEBAR_SELFTEST"} \
	"$@"
