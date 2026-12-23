#!/bin/sh
# Replace the plugin's prebuilt helpers with the ones CI built for HEAD.
# Push first and wait for the "helper" workflow's build jobs to finish.
set -eu
cd "$(dirname -- "$0")/.."
sha=$(git rev-parse HEAD)
# Pushes only: an open PR adds a second run for the commit, which builds nothing.
run=$(gh run list --workflow helper.yml --event push --commit "$sha" --limit 1 --json databaseId -q '.[0].databaseId')
if [ -z "$run" ]; then
    echo "no helper workflow run for $sha yet" >&2
    exit 1
fi
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
gh run download "$run" --dir "$tmp"
# Check both builds before touching the plugin, so a run that is still going
# or failed before one upload can't leave bin/ half updated.
for arch in x86_64 aarch64; do
    if [ ! -f "$tmp/autopodsd-$arch/autopodsd-$arch" ] || [ ! -f "$tmp/autopodsd-$arch/source-sha256" ]; then
        echo "run $run has no $arch helper yet; wait for both build jobs" >&2
        exit 1
    fi
done
if ! cmp -s "$tmp/autopodsd-x86_64/source-sha256" "$tmp/autopodsd-aarch64/source-sha256"; then
    echo "run $run built the two helpers from different source" >&2
    exit 1
fi
for arch in x86_64 aarch64; do
    install -m 755 "$tmp/autopodsd-$arch/autopodsd-$arch" "autopods/bin/autopodsd-$arch"
done
install -m 644 "$tmp/autopodsd-x86_64/source-sha256" autopods/bin/autopodsd.source-sha256
if [ "$(cat autopods/bin/autopodsd.source-sha256)" != "$(autopodsd/source-hash.sh)" ]; then
    echo "warning: the working tree's helper source differs from what CI built for $sha" >&2
fi
echo "updated from run $run ($sha)"
