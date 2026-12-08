#!/bin/bash
# keys = "fakeinput": uitest-fakeinput sends keys and the mouse through KWin's fake-input protocol (headless KWin, #29).
# Run by Dockerfile.wayland from this folder, with gcc and pkgconf installed; it must leave the binary in /usr/local/bin.
set -euo pipefail
pacman -S --noconfirm --needed plasma-wayland-protocols >/dev/null
P=/usr/share/plasma-wayland-protocols/fake-input.xml
wayland-scanner client-header "$P" fake-input-client-protocol.h
wayland-scanner private-code "$P" fake-input-protocol.c
gcc -O2 -o /usr/local/bin/uitest-fakeinput fakeinput.c fake-input-protocol.c -I. $(pkg-config --cflags --libs wayland-client)
test -x /usr/local/bin/uitest-fakeinput
