#!/bin/sh
# Put the interface library where the workspace expects it: osk/pkg.
#
# Blood can't build its `ui` library on Linux as an outside dependency yet (anomalyco/blood#229),
# but it can as part of the same workspace. So this fetches the exact packages ui/package.lock
# pins, copies them here, and leaves out their tests, which need more packages.
set -eu
cd "$(dirname -- "$0")"
# Older versions would be copied along with the pinned one.
rm -rf pkg ui/.blood/pkgs
(cd ui && blood pkg fetch)
for from in ui/.blood/pkgs/*/; do
    name=$(sed -n 's/^ *name: "\([a-z_.]*\)".*/\1/p' "$from/package.blood" | head -n 1)
    to=pkg/$(printf %s "$name" | tr . /)
    mkdir -p "$to"
    cp -r "$from/." "$to/"
done
chmod -R u+w pkg
find pkg -name '*_tests.blood' -delete
find pkg -name package.blood -exec sed -i -E '/^ *test_deps:/d; /marks: \[\.Test/d' {} +
# The library has no touch support on Linux yet, takes a press that a trackpad reports twice for two, and
# doesn't tell a window without the keyboard which modifiers are held. It also keeps waking up for a window
# that is hidden, and gets thrown out for hiding a layer surface that was just told its size.
git apply ui/touch.patch ui/repeats.patch ui/modifiers.patch ui/hidden.patch ui/unmap.patch
