# shellcheck shell=bash
# Sourced by the investigate/ scripts (no #! line: it is not run by itself).

# appimage_offset FILE: print where the AppImage's squashfs starts, the end of its ELF runtime (the section headers come last).
# Read from the header, so the AppImage is never run. Exit 1 if FILE has no ELF header.
appimage_offset() {
    python3 - "$1" 2>/dev/null <<'PY'
import struct, sys
h = open(sys.argv[1], "rb").read(64)
if h[:4] != b"\x7fELF": sys.exit(1)
if h[4] == 2: shoff, shentsize, shnum = struct.unpack_from("<Q", h, 0x28)[0], *struct.unpack_from("<HH", h, 0x3A)
else: shoff, shentsize, shnum = struct.unpack_from("<I", h, 0x20)[0], *struct.unpack_from("<HH", h, 0x2E)
print(shoff + shentsize * shnum)
PY
}
