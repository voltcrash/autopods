#!/bin/sh
# Clang for the interface library's C code: BLOOD_CC=$PWD/cc.sh blood test osk
# Blood clears the usual include path variables, so this adds wgpu-native. The app looks for
# that library next to itself first, then where it was built.
wgpu="${WGPU_NATIVE:-$HOME/.local/wgpu-native}"
# A Clang unpacked outside the system may lack its own headers; the system's fit the same version.
own=$(clang -print-resource-dir)
if [ ! -f "$own/include/stdbool.h" ] && [ -f "/usr/lib/clang/${own##*/}/include/stdbool.h" ]; then
    set -- -resource-dir "/usr/lib/clang/${own##*/}" "$@"
fi
exec clang -DUI_LINUX_HAS_WGPU=1 -isystem "$wgpu/include" -L"$wgpu/lib" \
    -Wl,-rpath,'$ORIGIN' -Wl,-rpath,"$wgpu/lib" -Qunused-arguments "$@"
