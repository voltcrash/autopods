#!/bin/sh
# Install look-up for this user: sh install.sh
# Goes to ~/.local, or to $PREFIX. Builds look-up and its dictionary first when they aren't there yet.
set -eu
cd "$(dirname -- "$0")"
prefix="${PREFIX:-$HOME/.local}"
wgpu="${WGPU_NATIVE:-$HOME/.local/wgpu-native}/lib/libwgpu_native.so"
[ -f look-up ] || ./build.sh
[ -f dictionary.txt ] || python3 dictionary/build.py
# A build downloaded from CI has the library next to it.
[ ! -f libwgpu_native.so ] || wgpu=libwgpu_native.so
lib="$prefix/lib/look-up"
mkdir -p "$lib" "$prefix/bin"
# Through new files: a running look-up keeps the old ones.
put() {
    install -m "$1" "$2" "$lib/$3.new"
    mv -f "$lib/$3.new" "$lib/$3"
}
put 755 look-up look-up
put 755 "$wgpu" libwgpu_native.so
put 644 dictionary.txt dictionary.txt
put 644 dictionary/NOTICE.txt NOTICE.txt
ln -sfn ../lib/look-up/look-up "$prefix/bin/look-up"
# The new one starts with the next look.
"$lib/look-up" quit
echo "Installed look-up in $prefix."
command -v tesseract >/dev/null || echo "It reads the screen with Tesseract, which isn't installed yet. The README says how."
case ":$PATH:" in
    *":$prefix/bin:"*) ;;
    *) echo "Add $prefix/bin to your PATH to run it as look-up." ;;
esac
