#!/bin/bash
# weston-scene.sh LABEL APPIMAGE [SECONDS] [--screen WxH] [--out DIR]
#
# Look inside weston while the game starts (docs/investigating.md, #123): weston-native exactly as environments.toml starts it, the
# game, then weston's scene graph (weston-debug scene-graph) and a screenshot through its VNC seat every 0.5 s. Use it when a weston
# check's result contradicts what you or a library's authors see: the scene graph is what the weston probe reads.
#
#   LABEL        names this look, e.g. up266 (letters, digits, . _ -); the output goes in <DIR>/<LABEL>/
#   APPIMAGE     the game to start
#   SECONDS      how long to sample (default 20: 40 samples, enough for the splash and the title screen)
#   --screen WxH weston's screen (default 1920x1080)
#   --out DIR    where the LABEL folder goes (default: results/weston-scene/ in this framework, which git ignores)
#
# Output: sg-NN.txt (scene graph) and shot-NN.png (screenshot) per sample, weston.log, game.log, and summary.txt from
# investigate/weston_scene.py: per sample, the game's windows, their subsurfaces (the title bar and borders libdecor draws, and
# whether each is mapped) and what the weston probe makes of the sample.
# Runs in the oolite-uitest-wayland image (build it with docker/build-images.sh or any `uitest run --env weston-native`).
# It keeps a CPU busy for the sampling time plus about 20 s: on a shared machine, run one at a time.
set -euo pipefail
FRAMEWORK=$(cd "$(dirname "$0")/.." && pwd); HERE=$(cd "$(dirname "$0")" && pwd)
die() { echo "weston-scene.sh: $*" >&2; exit 2; }
usage="Usage: weston-scene.sh LABEL APPIMAGE [SECONDS] [--screen WxH] [--out DIR]"
IMAGE=oolite-uitest-wayland

out="$FRAMEWORK/results/weston-scene"; screen=1920x1080; pos=()
while [ $# -gt 0 ]; do
    case $1 in
        --out) [ $# -ge 2 ] || die "--out needs a folder. $usage"; out=$2; shift 2 ;;
        --screen) [ $# -ge 2 ] || die "--screen needs WxH, e.g. 1920x1080. $usage"; screen=$2; shift 2 ;;
        -h|--help) sed -n '2,/^set -euo/p' "$0" | sed '$d; s/^# \{0,1\}//'; exit 0 ;;
        -*) die "unknown option $1. $usage" ;;
        *) pos+=("$1"); shift ;;
    esac
done
[ ${#pos[@]} -ge 2 ] && [ ${#pos[@]} -le 3 ] || die "needs LABEL and APPIMAGE. $usage"
label=${pos[0]}; app=${pos[1]}; secs=${pos[2]:-20}
[[ $label =~ ^[A-Za-z0-9._-]+$ ]] || die "LABEL '$label' may use only letters, digits, '.', '_' and '-' (it becomes a folder name)"
[ -f "$app" ] || die "AppImage '$app' does not exist"
[[ $secs =~ ^[0-9]+$ ]] && [ "$secs" -ge 1 ] && [ "$secs" -le 600 ] || die "SECONDS '$secs' must be a whole number from 1 to 600"
[[ $screen =~ ^([0-9]+)x([0-9]+)$ ]] || die "--screen '$screen' must be WxH, e.g. 1920x1080"
command -v docker >/dev/null || die "docker is not installed"
docker image inspect "$IMAGE" >/dev/null 2>&1 || die "image $IMAGE not found: run \`./uitest.py run LABEL:APPIMAGE --env weston-native --quick\` once, which builds it"

# weston's command line and config files, from environments.toml: the same weston the tests run
setup=$(PYTHONPATH="$FRAMEWORK/src" python3 - "$screen" <<'PY'
import json, shlex, sys
from oolite_ui_test_framework import registry
w, h = sys.argv[1].split("x")
e = registry.load()[0]["weston-native"]
print("START=" + shlex.quote(e.start[0].format(w=w, h=h)))
print("FILES=" + shlex.quote(json.dumps(e.files)))
PY
) || die "cannot read weston-native from environments.toml"
eval "$setup"

dest="$out/$label"
[ ! -e "$dest" ] || die "$dest already exists: remove it, or use another LABEL"
mkdir -p "$dest"; chmod 777 "$dest"
appdir=$(cd "$(dirname "$app")" && pwd); appname=$(basename "$app")
echo "weston-native ($screen), $appname, $secs s of samples -> $dest"

# The container stops the game and weston when its shell ends: no pkill, which would match the shell's own command line.
docker run --rm --init --name "oolite-weston-scene-$label" -v "$appdir/$appname":/app/game.AppImage:ro -v "$dest":/out \
    -e START="$START" -e FILES="$FILES" -e SAMPLES=$((secs * 2)) --entrypoint bash "$IMAGE" -c '
set -u
export XDG_RUNTIME_DIR=/tmp/rt XDG_SESSION_TYPE=wayland WAYLAND_DISPLAY=wl0; mkdir -p -m 700 "$XDG_RUNTIME_DIR"
python3 -c "import json, os, sys
for p, text in json.loads(sys.argv[1]).items():            # environments.toml files = { path = text }
    p = os.path.expanduser(p); os.makedirs(os.path.dirname(p), exist_ok=True); open(p, \"w\").write(text)" "$FILES"
eval "$START" > /out/weston.log 2>&1 &
for i in $(seq 40); do [ -S "$XDG_RUNTIME_DIR/wl0" ] && break; sleep 0.5; done
[ -S "$XDG_RUNTIME_DIR/wl0" ] || { echo "weston did not start: see weston.log" >&2; exit 1; }
mkfifo /tmp/vin; (uitest-vncinput < /tmp/vin > /out/vnc.log 2>&1 &); exec 3>/tmp/vin; echo ping >&3; sleep 2
mkdir -p /tmp/game && cp /app/game.AppImage /tmp/game/ && cd /tmp/game
APPIMAGE_EXTRACT_AND_RUN=1 SDL_VIDEODRIVER=wayland ./game.AppImage > /out/game.log 2>&1 &
for i in $(seq -w 1 "$SAMPLES"); do
    weston-debug scene-graph > "/out/sg-$i.txt" 2>&1
    echo "shot /out/shot-$i.png" >&3
    sleep 0.5
done
exit 0' || die "the container failed (exit $?): see $dest/weston.log and $dest/game.log"

python3 "$HERE/weston_scene.py" "$dest" > "$dest/summary.txt"
echo "summary: $dest/summary.txt"
tail -n 4 "$dest/summary.txt"
