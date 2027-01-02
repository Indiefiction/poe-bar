#!/bin/sh
# Run a command inside the clean Arch build root, as root of a private user
# namespace (no real root rights). The repository is mounted at /src.
#   packaging/buildroot.sh pacman -Syu
set -e
HERE=$(cd "$(dirname "$0")/.." && pwd)
ROOT=$HERE/build/arch/root.x86_64
[ -d "$ROOT" ] || { echo "no build root at $ROOT" >&2; exit 1; }
exec bwrap --unshare-user --uid 0 --gid 0 --unshare-pid --unshare-ipc --die-with-parent \
	--bind "$ROOT" / --dev /dev --proc /proc --tmpfs /tmp \
	--ro-bind /etc/resolv.conf /etc/resolv.conf \
	--bind "$HERE" /src \
	--clearenv --setenv HOME /root --setenv PATH /usr/local/bin:/usr/bin:/usr/sbin \
	--setenv LANG C.UTF-8 --setenv TERM dumb --chdir /src \
	"$@"
