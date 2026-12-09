# shellcheck shell=bash
# Shell functions shared by the investigate/ scripts, which source this file.

# appimage_offset FILE: print the byte where the AppImage's files (its squashfs) start, read from its header without running it.
# Exit 1 if FILE is not an ELF file.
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
