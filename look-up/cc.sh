#!/bin/sh
# Clang for Blood: BLOOD_CC=$PWD/cc.sh blood test app/src
# A Clang unpacked outside the system may lack its own headers; the system's fit the same version.
own=$(clang -print-resource-dir)
if [ ! -f "$own/include/stdbool.h" ] && [ -f "/usr/lib/clang/${own##*/}/include/stdbool.h" ]; then
    set -- -resource-dir "/usr/lib/clang/${own##*/}" "$@"
fi
exec clang -Qunused-arguments "$@"
