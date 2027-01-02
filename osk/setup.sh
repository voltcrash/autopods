#!/bin/sh
# Put the interface library where the workspace expects it: osk/pkg.
#
# Blood can't build its `ui` library on Linux as an outside dependency yet (anomalyco/blood#229),
# but it can as part of the same workspace. So this fetches the exact packages ui/package.lock
# pins, copies them here, and leaves out their tests, which need more packages.
set -eu
cd "$(dirname -- "$0")"
if [ -z "${WGPU_NATIVE:-}" ]; then ./build-wgpu.sh; fi
(cd ui && blood pkg fetch)
rm -rf pkg
for name in abi color gpu motion ui ui.authority ui.doc ui.handoff ui.render_plan ui.tokens; do
    from=$(cd ui && blood pkg info "$name" --json | python3 -c 'import json, sys; print(json.load(sys.stdin)["cache_path"])')
    test -n "$from" && test -f "$from/package.blood" || exit 1
    to=pkg/$(printf %s "$name" | tr . /)
    mkdir -p "$to"
    cp -r "$from/." "$to/"
done
chmod -R u+w pkg
find pkg -name '*_tests.blood' -delete
find pkg -name package.blood -exec sed -i -E '/^ *test_(deps|caps):/d; /marks: \[\.Test/d' {} +
# What each patch is for is in README.md, under Building. The later ones build on the earlier ones.
for patch in touch repeats modifiers idle gpu memory atlas avoid layout drag resize screen output typing hold emoji sound entry closed; do git apply "ui/$patch.patch"; done
# Only a complete, patched workspace can be reused on the next build.
cp ui/package.lock pkg/ui.lock
