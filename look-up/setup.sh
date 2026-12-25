#!/bin/sh
# Put the libraries where the workspace expects them: look-up/pkg.
#
# The interface library is the one osk uses, with the same changes to it and one more. The image decoder comes
# from pin/, checked against its lock.
set -eu
cd "$(dirname -- "$0")"
../osk/setup.sh
rm -rf pkg pin/.blood/pkgs
cp -r ../osk/pkg pkg
# It draws with Vulkan, but starts OpenGL as well.
git apply ui/vulkan.patch
(cd pin && blood pkg fetch)
cp -r pin/.blood/pkgs/*/ pkg/image
chmod -R u+w pkg/image
find pkg/image -name '*_tests.blood' -delete
sed -i -E '/^ *test_(deps|caps):/d; /marks: \[\.Test/d' pkg/image/package.blood
