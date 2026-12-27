#!/bin/sh
# Build look-up: ./build.sh [output file]
# Needs Clang 19 or later, and the development packages of FreeType, HarfBuzz, Cairo, Fontconfig and libxkbcommon.
set -eu
out=$(readlink -f -- "${1:-$(dirname -- "$0")/look-up}")
cd "$(dirname -- "$0")"
[ -d pkg ] || ./setup.sh
BLOOD_CC="$PWD/cc.sh" BLOOD_CPU=generic exec blood build lookup.main --release -o "$out"
