#!/bin/bash
# swap-lib.sh APPIMAGE PATH_IN_APPIMAGE=REPLACEMENT [PATH_IN_APPIMAGE=REPLACEMENT ...] --label LABEL [--out DIR]
#
# A control build for "is this bug ours or a library's?" (docs/investigating.md, #123): the same AppImage with only the named files
# replaced, so a test that changes result between the two can only be those files.
#
#   PATH_IN_APPIMAGE  a file inside the AppImage, as `unsquashfs -l` lists it without the squashfs-root/ prefix, e.g. lib/libdecor-0.so.0
#   REPLACEMENT       the file to put there instead
#   --label LABEL     names the change (letters, digits, . _ -), e.g. libdecor-rs-0.1.3; the result is <AppImage stem>+<LABEL>.AppImage
#   --out DIR         where the result's folder goes (default: work/scratch/ in this framework, which git ignores)
#
# The result is alone in its own folder, <DIR>/<stem>+<LABEL>/, because `uitest run` copies everything next to an AppImage into the
# game's folder. The AppImage is never run: its runtime's length comes from its ELF header, and unsquashfs reads the files.
# Every swapped file is read back from the new AppImage and compared byte for byte; any difference is an error.
# Needs: python3, unsquashfs and mksquashfs (squashfs-tools 4.4 or later, for -o).
set -euo pipefail
. "$(dirname "$0")/lib.sh"
FRAMEWORK=$(cd "$(dirname "$0")/.." && pwd)
die() { echo "swap-lib.sh: $*" >&2; exit 2; }
usage="Usage: swap-lib.sh APPIMAGE PATH_IN_APPIMAGE=REPLACEMENT [...] --label LABEL [--out DIR]"

app='' label='' out="$FRAMEWORK/work/scratch"; swaps=()
while [ $# -gt 0 ]; do
    case $1 in
        --label) [ $# -ge 2 ] || die "--label needs a value, e.g. --label libdecor-rs-0.1.3. $usage"; label=$2; shift 2 ;;
        --out) [ $# -ge 2 ] || die "--out needs a folder. $usage"; out=$2; shift 2 ;;
        -h|--help) sed -n '2,/^set -euo/p' "$0" | sed '$d; s/^# \{0,1\}//'; exit 0 ;;
        -*) die "unknown option $1. $usage" ;;
        *=*) swaps+=("$1"); shift ;;
        *) [ -z "$app" ] || die "two AppImages given ('$app', '$1'): give one, then PATH=REPLACEMENT pairs. $usage"; app=$1; shift ;;
    esac
done
[ -n "$app" ] || die "no AppImage given. $usage"
[ -f "$app" ] || die "AppImage '$app' does not exist"
[ ${#swaps[@]} -gt 0 ] || die "nothing to swap: give PATH_IN_APPIMAGE=REPLACEMENT, e.g. lib/libdecor-0.so.0=/path/libdecor-0.so.0. $usage"
[ -n "$label" ] || die "no --label: name the change, e.g. --label libdecor-rs-0.1.3 (it becomes part of the file name). $usage"
[[ $label =~ ^[A-Za-z0-9._-]+$ ]] || die "--label '$label' may use only letters, digits, '.', '_' and '-' (it becomes part of the file name)"
for t in python3 unsquashfs mksquashfs; do command -v $t >/dev/null || die "$t is not installed (squashfs-tools, python3)"; done

# The AppImage runtime is an ELF file; the squashfs starts where its section headers end.
offset=$(appimage_offset "$app") || die "'$app' is not an AppImage (no ELF runtime in front)"
comp=$(unsquashfs -s -o "$offset" "$app" 2>/dev/null | sed -n 's/^Compression //p') || true
[ -n "$comp" ] || die "'$app' has no squashfs at byte $offset: is it a type 2 AppImage?"

stem=$(basename "$app" .AppImage); name="$stem+$label"; dest="$out/$name"
[ ! -e "$dest" ] || die "$dest already exists: remove it, or use another --label"
mkdir -p "$out"; work=$(mktemp -d "$out/.swap-lib.XXXXXX")
trap 'rm -rf -- "$work"' EXIT

# Check every pair before unpacking 300 MB.
listing=$(unsquashfs -l -o "$offset" "$app" | sed -n 's|^squashfs-root/||p')
links=$(unsquashfs -lls -o "$offset" "$app" | sed -n 's|^l.* squashfs-root/\(.*\) -> \(.*\)$|\1 -> \2|p')
for s in "${swaps[@]}"; do
    path=${s%%=*}; repl=${s#*=}
    [ -n "$path" ] && [ -n "$repl" ] || die "'$s' is not PATH_IN_APPIMAGE=REPLACEMENT"
    case $path in /*|*..*) die "'$path': give the path inside the AppImage without a leading / or '..', e.g. lib/libdecor-0.so.0" ;; esac
    if ! grep -qxF -- "$path" <<<"$listing"; then
        like=$(grep -F -- "$(basename "$path" | cut -d. -f1)" <<<"$listing" | head -5 | tr '\n' ' ' || true)
        die "'$path' is not in $app. Similar names: ${like:-none}. To list them all: unsquashfs -l -o $offset '$app'"
    fi
    link=$(grep -F -- "$path -> " <<<"$links" | head -1 || true)
    [ -z "$link" ] || die "'$path' is a link (${link}): swap the file it points to instead"
    [ -f "$repl" ] || die "replacement '$repl' for $path does not exist"
done

unsquashfs -q -n -o "$offset" -d "$work/root" "$app" >/dev/null
for s in "${swaps[@]}"; do
    path=${s%%=*}; repl=${s#*=}
    mode=$(stat -c %a "$work/root/$path")
    cp -- "$repl" "$work/root/$path"; chmod "$mode" "$work/root/$path"
    echo "swapped $path ($(stat -c %s "$repl") bytes, from $repl)"
done
mksquashfs "$work/root" "$work/fs" -root-owned -noappend -comp "$comp" -quiet >/dev/null
mkdir "$dest"
{ head -c "$offset" "$app"; cat "$work/fs"; } > "$dest/$name.AppImage"
chmod 755 "$dest/$name.AppImage"

for s in "${swaps[@]}"; do
    path=${s%%=*}; repl=${s#*=}
    rm -rf -- "$work/check"
    unsquashfs -q -n -o "$offset" -d "$work/check" "$dest/$name.AppImage" "$path" >/dev/null
    cmp -s -- "$repl" "$work/check/$path" || { rm -rf -- "$dest"; die "check failed: $path in the new AppImage differs from $repl"; }
done
echo "checked: every swapped file matches its replacement byte for byte"
echo "$dest/$name.AppImage"
