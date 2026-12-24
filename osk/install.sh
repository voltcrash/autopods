#!/bin/sh
# Install osk for this user: sh install.sh
# Goes to ~/.local, or to $PREFIX. Builds osk first when it isn't built yet.
set -eu
cd "$(dirname -- "$0")"
prefix="${PREFIX:-$HOME/.local}"
wgpu="${WGPU_NATIVE:-$HOME/.local/wgpu-native}/lib/libwgpu_native.so"
[ -f osk ] || ./build.sh
# A build downloaded from CI has the library next to it.
[ ! -f libwgpu_native.so ] || wgpu=libwgpu_native.so
mkdir -p "$prefix/lib/osk" "$prefix/bin" "$prefix/share/applications"
# Through new files: a running osk keeps the old ones.
for file in osk "$wgpu"; do
    name=$(basename -- "$file")
    install -m 755 "$file" "$prefix/lib/osk/$name.new"
    mv -f "$prefix/lib/osk/$name.new" "$prefix/lib/osk/$name"
done
ln -sfn ../lib/osk/osk "$prefix/bin/osk"
cat > "$prefix/share/applications/osk.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=osk
GenericName=On-Screen Keyboard
Comment=Type with the pointer
Exec="$prefix/lib/osk/osk" toggle
Icon=input-keyboard
Categories=Utility;Accessibility;
EOF
# A hidden keyboard keeps running too, as it was before.
"$prefix/lib/osk/osk" quit
# A helper that runs from before can't start the new keyboard. This takes its place, and ends at
# once when the settings have no use for it.
"$prefix/lib/osk/osk" watch >/dev/null 2>&1 </dev/null &
echo "Installed osk in $prefix."
case ":$PATH:" in
    *":$prefix/bin:"*) ;;
    *) echo "Add $prefix/bin to your PATH to run it as osk." ;;
esac
