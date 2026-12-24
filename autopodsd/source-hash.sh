#!/bin/sh
# Print a hash of everything the helper binary is built from, and of the Blood
# version CI builds it with. CI records it next to the prebuilt binaries and
# fails when they fall behind either.
cd "$(dirname -- "$0")" || exit 1
blood=$(sed -n 's/^  BLOOD: //p' ../.github/workflows/helper.yml)
[ -n "$blood" ] || { echo "no Blood version in helper.yml" >&2; exit 1; }
{
    echo "blood $blood"
    find build.sh package.blood src -type f -print0 | LC_ALL=C sort -z | xargs -0 sha256sum
} | sha256sum | cut -d' ' -f1
