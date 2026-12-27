#!/bin/sh
# Build osk: ./build.sh [output file]
# Needs Clang 19+, the graphics build described in README.md and the
# development packages for Wayland, XCB, xkbcommon, FreeType, HarfBuzz and Fontconfig.
set -eu
out=$(readlink -f -- "${1:-$(dirname -- "$0")/osk}")
cd "$(dirname -- "$0")"
cmp -s ui/package.lock pkg/ui.lock && [ -f "${WGPU_NATIVE:-$PWD/.wgpu}/lib/libwgpu_native.so" ] || ./setup.sh
BLOOD_CC="$PWD/cc.sh" BLOOD_CPU=generic exec blood build osk.main --release -o "$out"
