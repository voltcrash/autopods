#!/bin/sh
# Install hard-press for the whole computer: sudo sh install.sh [STRENGTH]
# STRENGTH is that of the second click, 1 to 255, instead of 144. Run it again to change that.
# It needs a C compiler.
# To take it out again: sudo sh install.sh remove
set -eu
cd "$(dirname -- "$0")"
settings=/etc/hard-press.conf
editor=/usr/local/bin/hard-press-settings
bin=/usr/local/libexec/hard-press
unit=/etc/systemd/system/hard-press.service
rules=/etc/udev/rules.d/70-hard-press.rules
filter=/etc/systemd/system/hard-press.service.d/filter.conf
[ "$(id -u)" = 0 ] || { echo "It needs sudo." >&2; exit 1; }

apply() {
    systemctl daemon-reload
    udevadm control --reload
    udevadm trigger --action=change --settle --subsystem-match=input --subsystem-match=hidraw
}

if [ "${1:-}" = remove ]; then
    systemctl stop hard-press.service || true
    rm -f "$bin" "$unit" "$rules" "$filter" "$settings" "$editor"
    apply
    echo "Removed hard-press."
    exit
fi

case ${2:-} in
    filter)
        [ -c /dev/uinput ] || { echo "Load uinput first." >&2; exit 1; }
        systemd-analyze compare-versions "$(systemctl --version | head -1 | cut -d" " -f2)" ge 253 || exit 1 ;;
    ""|direct) ;;
    *) echo "Use filter or direct." >&2; exit 1 ;;
esac
strength=${1:-}
case $strength in
    '' | [1-9] | [1-9][0-9] | 1[0-9][0-9] | 2[0-4][0-9] | 25[0-5]) ;;
    *) echo "The strength is a number, 1 to 255." >&2; exit 1 ;;
esac
case ${3:-} in
    live)
        : "${SUDO_UID:?Run with sudo from your desktop account}"
        command -v setfacl >/dev/null || { echo "Install acl first." >&2; exit 1; } ;;
    "") ;;
    *) echo "Use live to enable settings." >&2; exit 1 ;;
esac
mkdir -p "${bin%/*}"
${CC:-cc} -std=c11 -D_GNU_SOURCE -O2 -Wall hard-press.c -o "$bin.new"
chmod 755 "$bin.new"
mv -f "$bin.new" "$bin"
sed "s/@STRENGTH@/$strength/" hard-press.service > "$unit"
chmod 644 "$unit"
install -m 644 hard-press.rules "$rules"
case ${2:-} in
    filter) install -Dm644 filter.conf "$filter" ;;
    direct) rm -f "$filter" ;;
esac
if [ "${3:-}" = live ]; then
    if [ ! -e "$settings" ]; then
        printf 'medium %s 24 short\n' "${strength:-144}" > "$settings"
    fi
    chmod 644 "$settings"
    setfacl -b "$settings"
    setfacl -m "u:$SUDO_UID:rw" "$settings"
    install -Dm755 hard-press-settings "$editor"
fi
if [ -e "$settings" ] && [ -n "$strength" ]; then
    "$editor" --strength "$strength"
fi
# For SELinux
if command -v restorecon >/dev/null; then restorecon "$bin" "$unit" "$rules"; fi
apply
if [ ! -e /dev/hardpress/trackpad ] || [ ! -e /dev/hardpress/key ] || [ ! -e /dev/hardpress/motor ]; then
    echo "Installed, but this computer doesn't have the trackpad it is for." >&2
    exit 1
fi
systemctl restart hard-press.service
echo "Installed hard-press."
