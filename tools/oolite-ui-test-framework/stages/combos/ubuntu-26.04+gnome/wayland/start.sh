#!/bin/bash
# start.sh for Ubuntu 26.04 + GNOME, Wayland: Ubuntu's XDG_CURRENT_DESKTOP (ubuntu:GNOME), then GNOME's own start.sh (which also
# starts the fake logind a container needs; it moved there when Arch's GNOME needed it too, #45).
. "${UITEST_STAGES:?UITEST_STAGES is not set: run stages through \`stage.sh NAME\` inside the container started by \`uitest stages shell DISTRO DESKTOP SESSION --build APPIMAGE\`}/common/lib.sh"
UITEST_XDG_CURRENT_DESKTOP=ubuntu:GNOME exec bash "$UITEST_STAGES/desktops/gnome/wayland/start.sh" "$@"
