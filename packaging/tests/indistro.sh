#!/bin/sh
# Run a command inside another distribution's root file system (build/distros/NAME)
# as the current user, with the session's Wayland/X11/D-Bus sockets. The
# AppImage ($POEBAR_APPIMAGE, default: the prototype) is visible at /tmp/PoE-Bar.AppImage;
# build/distros/appdir (an unpacked copy) at /tmp/poebar.
#   packaging/tests/indistro.sh ubuntu-22.04 /tmp/poebar/AppRun --selftest 4
set -e
HERE=$(cd "$(dirname "$0")/../.." && pwd)
ROOT=$HERE/build/distros/$1
shift
BUSBIND=""
case "${DBUS_SESSION_BUS_ADDRESS:-}" in
	unix:path=/tmp/*)
		BUSBIND=${DBUS_SESSION_BUS_ADDRESS#unix:path=}; BUSBIND=${BUSBIND%%,*};;
esac
exec bwrap --unshare-user --uid "$(id -u)" --gid "$(id -g)" --unshare-pid --die-with-parent \
	--ro-bind "$ROOT" / --dev /dev --proc /proc --tmpfs /tmp --tmpfs /run \
	--bind "$XDG_RUNTIME_DIR" "$XDG_RUNTIME_DIR" \
	--ro-bind-try /tmp/.X11-unix /tmp/.X11-unix \
	${BUSBIND:+--bind "$BUSBIND" "$BUSBIND"} \
	--ro-bind "${POEBAR_APPIMAGE:-$HERE/dist/PoE-Bar-Prototype-x86_64.AppImage}" /tmp/PoE-Bar.AppImage \
	--ro-bind "$HERE/build/distros/appdir" /tmp/poebar \
	--clearenv --setenv HOME /tmp --setenv PATH /usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin \
	--setenv LANG C.UTF-8 --setenv XDG_RUNTIME_DIR "$XDG_RUNTIME_DIR" \
	--setenv WAYLAND_DISPLAY "${WAYLAND_DISPLAY:-}" --setenv DISPLAY "${DISPLAY:-}" \
	--setenv XAUTHORITY "${XAUTHORITY:-}" \
	--setenv DBUS_SESSION_BUS_ADDRESS "${DBUS_SESSION_BUS_ADDRESS:-}" \
	--setenv XDG_CURRENT_DESKTOP "${XDG_CURRENT_DESKTOP:-}" \
	${GDK_BACKEND:+--setenv GDK_BACKEND "$GDK_BACKEND"} \
	${POEBAR_DEMO_PID:+--setenv POEBAR_DEMO_PID "$POEBAR_DEMO_PID"} \
	${POEBAR_SELFTEST:+--setenv POEBAR_SELFTEST "$POEBAR_SELFTEST"} \
	"$@"
