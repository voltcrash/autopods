#!/bin/sh
# Build look-up: ./build.sh [output file]
# Needs what osk needs: Clang 19+, wgpu-native v29 in $WGPU_NATIVE (default ~/.local/wgpu-native),
# and the development packages for Wayland, XCB, xkbcommon, FreeType, HarfBuzz and Fontconfig.
set -eu
out=$(readlink -f -- "${1:-$(dirname -- "$0")/look-up}")
cd "$(dirname -- "$0")"
[ -d pkg ] || ./setup.sh
BLOOD_CC="$PWD/../osk/cc.sh" BLOOD_CPU=generic exec blood build lookup.main --release -o "$out"
