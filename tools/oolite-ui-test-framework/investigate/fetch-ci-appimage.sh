#!/bin/bash
# fetch-ci-appimage.sh REPO RUN_ID [ARTIFACT] [--out DIR]
#
# Download the AppImage a GitHub Actions run built, ready for `uitest run` (docs/investigating.md, #123), and say what it bundles.
#
#   REPO      owner/name, e.g. OoliteProject/oolite
#   RUN_ID    the run's number, from its URL: .../actions/runs/<RUN_ID>
#   ARTIFACT  the artifact's name (default oolite-linux-appimage-deployment; the quickjs build is oolite-linux-appimage-deployment-quickjs)
#   --out DIR where the AppImage's folder goes (default: work/scratch/ in this framework, which git ignores)
#
# The AppImage ends up alone in <DIR>/ci-<RUN_ID>-<ARTIFACT>/, because `uitest run` copies everything next to an AppImage.
# It fetches the artifact's zip through the API rather than `gh run download`, which refused this artifact with a false
# "would result in path traversal" (2026-12-09). The zip must hold exactly one .AppImage at its top level, or nothing is unpacked.
# Then it prints what the build bundles, with the evidence for each line:
#   - the libraries under lib/ whose names say their version (libSDL3.so.0.x.y);
#   - lines from the run's AppImage job logs that name a libdecor package and version (the AppImages bundle libdecor-rs, whose
#     library has no version string);
#   - the SHA-256 of the bundled libdecor's code (.text section), to compare with a package's: `investigate/text-sha.sh FILE`.
# The AppImage is never run. Needs: gh (logged in), unzip, python3, unsquashfs, objcopy.
set -euo pipefail
. "$(dirname "$0")/lib.sh"
FRAMEWORK=$(cd "$(dirname "$0")/.." && pwd); HERE=$(cd "$(dirname "$0")" && pwd)
die() { echo "fetch-ci-appimage.sh: $*" >&2; exit 2; }
usage="Usage: fetch-ci-appimage.sh REPO RUN_ID [ARTIFACT] [--out DIR]"

out="$FRAMEWORK/work/scratch"; pos=()
while [ $# -gt 0 ]; do
    case $1 in
        --out) [ $# -ge 2 ] || die "--out needs a folder. $usage"; out=$2; shift 2 ;;
        -h|--help) sed -n '2,/^set -euo/p' "$0" | sed '$d; s/^# \{0,1\}//'; exit 0 ;;
        -*) die "unknown option $1. $usage" ;;
        *) pos+=("$1"); shift ;;
    esac
done
[ ${#pos[@]} -ge 2 ] && [ ${#pos[@]} -le 3 ] || die "needs REPO and RUN_ID. $usage"
repo=${pos[0]}; run=${pos[1]}; artifact=${pos[2]:-oolite-linux-appimage-deployment}
[[ $repo =~ ^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$ ]] || die "REPO '$repo' is not owner/name, e.g. OoliteProject/oolite"
[[ $run =~ ^[0-9]+$ ]] || die "RUN_ID '$run' is not a number: take it from the run's URL, .../actions/runs/<RUN_ID>"
[[ $artifact =~ ^[A-Za-z0-9._-]+$ ]] || die "ARTIFACT '$artifact' is not a plain artifact name"
for t in gh unzip python3 unsquashfs objcopy; do command -v $t >/dev/null || die "$t is not installed"; done

id=$(gh api "repos/$repo/actions/runs/$run/artifacts?per_page=100" --jq ".artifacts[] | select(.name == \"$artifact\" and .expired == false) | .id" | head -1) \
    || die "cannot read run $run of $repo (is gh logged in, and does the run exist?)"
if [ -z "$id" ]; then
    have=$(gh api "repos/$repo/actions/runs/$run/artifacts?per_page=100" --jq '[.artifacts[] | "\(.name)\(if .expired then " (expired)" else "" end)"] | join(", ")')
    die "run $run has no unexpired artifact '$artifact'. It has: ${have:-none}"
fi
dest="$out/ci-$run-$artifact"
[ ! -e "$dest" ] || die "$dest already exists: remove it to fetch again"
mkdir -p "$out"; work=$(mktemp -d "$out/.fetch-ci.XXXXXX"); trap 'rm -rf -- "$work"' EXIT

echo "downloading artifact $artifact (id $id) of $repo run $run"
gh api "repos/$repo/actions/artifacts/$id/zip" > "$work/a.zip"
names=$(unzip -Z1 "$work/a.zip")
[ "$(wc -l <<<"$names")" -eq 1 ] && [[ $names =~ ^[^/]+\.AppImage$ ]] && [[ $names != *..* ]] \
    || die "the artifact should hold one .AppImage at its top level; it holds: $(tr '\n' ' ' <<<"$names")"
mkdir "$dest"; unzip -q "$work/a.zip" -d "$dest"; chmod 755 "$dest/$names"
app="$dest/$names"
echo "$app"
echo "sha256 $(sha256sum "$app" | cut -c1-12)"

offset=$(appimage_offset "$app") || die "$app is not an AppImage (no ELF runtime in front)"

echo "== bundled libraries whose file names give a version"
unsquashfs -l -o "$offset" "$app" | sed -n 's|^squashfs-root/\(lib/lib[^/]*\.so\.[0-9]*\.[0-9][0-9.]*\)$|  \1|p' | grep -iE "sdl|decor|wayland|gtk|cairo" || echo "  (none)"
echo "== libdecor package lines in the run's AppImage build logs"
jobs=$(gh api "repos/$repo/actions/runs/$run/jobs?per_page=100" --jq '.jobs[] | select(.name | test("appimage"; "i")) | "\(.id) \(.name)"')
found=0
while read -r jid jname; do
    [ -n "$jid" ] || continue
    lines=$(gh api "repos/$repo/actions/jobs/$jid/logs" 2>/dev/null | sed 's/^[0-9TZ:.-]* //' | grep -E "^libdecor[-a-z]* +[0-9][^ ]* " | sort -u || true)
    [ -n "$lines" ] && { echo "  $jname:"; sed 's/^/    /' <<<"$lines"; found=1; }
done <<<"$jobs"
[ $found = 1 ] || echo "  (none: the logs have expired, or the build installed no libdecor package)"
echo "== bundled libdecor's code"
lib=$(unsquashfs -l -o "$offset" "$app" | sed -n 's|^squashfs-root/\(lib/libdecor-0\.so\.0\)$|\1|p')
if [ -n "$lib" ]; then
    unsquashfs -q -n -o "$offset" -d "$work/x" "$app" "$lib" >/dev/null
    echo "  $lib .text sha256 $("$HERE/text-sha.sh" "$work/x/$lib")"
else echo "  (no lib/libdecor-0.so.0)"; fi
