#!/bin/sh
# Put the image decoder where the workspace expects it: look-up/pkg/image. It comes from pin/, checked
# against its lock.
set -eu
cd "$(dirname -- "$0")"
rm -rf pkg pin/.blood/pkgs
(cd pin && blood pkg fetch)
mkdir pkg
cp -r pin/.blood/pkgs/*/ pkg/image
chmod -R u+w pkg/image
# Its tests need more packages.
find pkg/image -name '*_tests.blood' -delete
sed -i -E '/^ *test_(deps|caps):/d; /marks: \[\.Test/d' pkg/image/package.blood
