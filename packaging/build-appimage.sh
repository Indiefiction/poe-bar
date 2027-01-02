#!/bin/sh
# Build the PoE Bar AppImage (AppImage edition) in the clean Arch build root.
#   packaging/build-appimage.sh
# Needs build/arch (see PLAN-AppImage.md) and build/tools/quick-sharun.sh.
# Result: dist/PoE-Bar-<version>-x86_64.AppImage, its package list and SHA256SUMS.
set -e
HERE=$(cd "$(dirname "$0")/.." && pwd)
cd "$HERE"

# Fonts: Noto Serif and Noto Serif Display (SIL OFL 1.1), regular/medium/bold with
# italics, taken from this system's noto-fonts package; plus the license text.
F=build/fonts
rm -rf "$F"
mkdir -p "$F"
for fam in NotoSerif NotoSerifDisplay; do
	for w in Regular Italic Medium MediumItalic Bold BoldItalic; do
		cp "/usr/share/fonts/noto/$fam-$w.ttf" "$F/"
	done
done
{
	echo "Copyright 2022 The Noto Project Authors (https://github.com/notofonts/latin-greek-cyrillic)"
	echo
	sed -n '6,$p' /usr/share/doc/systemd/LICENSES/OFL-1.1.txt
} > "$F/OFL.txt"

# the version the build calls itself (selfupdate.py compares it with the releases): POEBAR_VERSION=0.2.0-dev.16
ver=${POEBAR_VERSION:-$(sed -n 's/^__version__ = "\(.*\)"/\1/p' src/poe_bar/app.py)-dev}
mkdir -p build
printf '%s\n' "$ver" > build/version-appimage.txt

# what the windows over the game need (PoE 2 prices, remnants): numpy, Pillow, tesseract with English data
packaging/buildroot.sh pacman -Syu --needed --noconfirm python-numpy python-pillow tesseract tesseract-data-eng

packaging/buildroot.sh sh packaging/appimage/build-inroot.sh

mkdir -p dist
src=$(ls build/appimage/out/*.AppImage)
dst=dist/PoE-Bar-$ver-x86_64.AppImage
cp "$src" "$dst"
cp build/appimage/out/packages.txt "dist/PoE-Bar-$ver-packages.txt"
(cd dist && sha256sum "PoE-Bar-$ver-x86_64.AppImage" > "PoE-Bar-$ver-x86_64.AppImage.sha256")
ls -la dist
