#!/bin/sh
# Put the image decoder where the workspace expects it: look-up/pkg/image. It comes from pin/, checked
# against its lock.
set -eu
cd "$(dirname -- "$0")"
(cd pin && blood pkg fetch)
# Ask Blood for the verified package, including when the cache is relocated.
decoder=$(cd pin && blood pkg info image --json | python3 -c 'import json, sys; print(json.load(sys.stdin)["cache_path"])')
test -n "$decoder" && test -f "$decoder/package.blood" || exit 1
rm -rf pkg
mkdir pkg
cp -R "$decoder" pkg/image
chmod -R u+w pkg/image
# Its tests need more packages.
find pkg/image -name '*_tests.blood' -delete
sed -i -E '/^ *test_(deps|caps):/d; /marks: \[\.Test/d' pkg/image/package.blood
