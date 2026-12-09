#!/bin/bash
# text-sha.sh LIBRARY: the first 16 hex digits of the SHA-256 of LIBRARY's code (its .text section) (docs/investigating.md, #123).
# Two copies of one build of a library have the same code even when the files differ: the AppImage build rewrites a bundled
# library's headers (its RPATH, for one), so compare a bundled library with a package's this way, not with the whole file.
set -euo pipefail
[ $# -eq 1 ] || { echo "Usage: text-sha.sh LIBRARY" >&2; exit 2; }
[ -f "$1" ] || { echo "text-sha.sh: '$1' does not exist" >&2; exit 2; }
command -v objcopy >/dev/null || { echo "text-sha.sh: objcopy is not installed (binutils)" >&2; exit 2; }
t=$(mktemp); trap 'rm -f -- "$t"' EXIT
objcopy -O binary --only-section=.text "$1" "$t" 2>/dev/null || { echo "text-sha.sh: '$1' is not an ELF library" >&2; exit 2; }
[ -s "$t" ] || { echo "text-sha.sh: '$1' has no .text section" >&2; exit 2; }
sha256sum "$t" | cut -c1-16
