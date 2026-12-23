#!/bin/sh
# Build the release helper: autopodsd/build.sh <output file>
set -eu
[ $# -eq 1 ] || { echo "usage: $0 <output file>" >&2; exit 2; }
out=$(readlink -f -- "$1")
cd "$(dirname -- "$0")"
# "generic" runs on every x86_64 and aarch64 CPU; the default needs AVX2 or Armv8.2.
BLOOD_CPU=generic exec blood build autopodsd.main --release --opt s -o "$out"
