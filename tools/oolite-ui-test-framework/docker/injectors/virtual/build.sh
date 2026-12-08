#!/bin/bash
# keys = "virtual": uitest-wlrinput sends keys and the mouse through the standard virtual-keyboard and virtual-pointer protocols
# (sway native, #44). virtual-keyboard-unstable-v1.xml is from wlroots 0.19.0: no Arch package ships it.
# Run by Dockerfile.wayland from this folder, with gcc and pkgconf installed; it must leave the binary in /usr/local/bin.
set -euo pipefail
pacman -S --noconfirm --needed wayland-protocols wlr-protocols >/dev/null
VP=/usr/share/wlr-protocols/unstable/wlr-virtual-pointer-unstable-v1.xml
wayland-scanner client-header virtual-keyboard-unstable-v1.xml virtual-keyboard-unstable-v1-client-protocol.h
wayland-scanner private-code virtual-keyboard-unstable-v1.xml virtual-keyboard-protocol.c
wayland-scanner client-header "$VP" wlr-virtual-pointer-unstable-v1-client-protocol.h
wayland-scanner private-code "$VP" virtual-pointer-protocol.c
gcc -O2 -o /usr/local/bin/uitest-wlrinput wlrinput.c virtual-keyboard-protocol.c virtual-pointer-protocol.c -I. \
    $(pkg-config --cflags --libs wayland-client xkbcommon)
test -x /usr/local/bin/uitest-wlrinput
