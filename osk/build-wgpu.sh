#!/bin/sh
# wgpu-native v29.0.1.1 predates WGPUMemoryHints. Keep the headers and library together.
set -eu
cd "$(dirname -- "$0")"
rev=418b61e84a87cfb3230f11f89ec7230b43dd6f8d
mkdir -p .wgpu/src .wgpu/include/webgpu .wgpu/lib
cd .wgpu/src
if [ ! -d .git ]; then git init -q --object-format=sha1; fi
if ! git cat-file -e "$rev" 2>/dev/null; then
    git fetch --depth 1 https://github.com/gfx-rs/wgpu-native "$rev"
fi
git checkout -q --detach "$rev"
git submodule update --init --depth 1 ffi/webgpu-headers
# Use the installed toolchain, without rustup downloading upstream's development tools.
export RUSTUP_TOOLCHAIN="${RUSTUP_TOOLCHAIN:-stable}"
# Match cc.sh when Clang was unpacked without its builtin headers.
own=$(clang -print-resource-dir)
if [ ! -f "$own/include/stddef.h" ] && [ -f "/usr/lib/clang/${own##*/}/include/stddef.h" ]; then
    export BINDGEN_EXTRA_CLANG_ARGS="${BINDGEN_EXTRA_CLANG_ARGS:-} -isystem /usr/lib/clang/${own##*/}/include"
fi
CARGO_TARGET_DIR="$PWD/target" cargo build --locked --release --no-default-features --features vulkan,wgsl
cp ffi/wgpu.h ffi/webgpu-headers/webgpu.h ../include/webgpu/
install -m 755 target/release/libwgpu_native.so ../lib/
