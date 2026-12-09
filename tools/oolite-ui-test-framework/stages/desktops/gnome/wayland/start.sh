#!/bin/bash
# start.sh: GNOME Shell as a headless Wayland session (gnome-shell --headless --wayland), on a virtual monitor of
# $UITEST_SCREEN (default 1920x1080), with software rendering. XWayland comes up for X11 clients (the game in x11 mode).
# gnome-shell needs logind, which a container does not have: without one, this starts a system bus with python-dbusmock's logind
# (every distro's GNOME needs it in a container: Ubuntu 26.04, Arch, #45).
# Saves the session's variables (WAYLAND_DISPLAY, DISPLAY, XAUTHORITY, DBUS_SESSION_BUS_ADDRESS ...) for later stages.
. "${UITEST_STAGES:?UITEST_STAGES is not set: run stages through \`stage.sh NAME\` inside the container started by \`uitest stages shell DISTRO DESKTOP SESSION --build APPIMAGE\`}/common/lib.sh"
. "$UITEST_STAGES/desktops/gnome/wayland/gnome.sh"
screen=${UITEST_SCREEN:-1920x1080}
[[ $screen =~ ^[0-9]+x[0-9]+$ ]] || die "UITEST_SCREEN must be WxH, e.g. 1920x1080, not '$screen'"
need_cmd gnome-shell dbus-daemon gdbus python3 sudo
[ -S /run/dbus/system_bus_socket ] || { sudo mkdir -p /run/dbus && sudo dbus-daemon --system --fork; } || die "cannot start the system bus: the user needs passwordless sudo (the stages image sets that up for player)"
if ! gdbus introspect --system -d org.freedesktop.login1 -o /org/freedesktop/login1 >/dev/null 2>&1; then
    sudo python3 -m dbusmock --system --template logind >"$UITEST_LOGS/logind-mock.log" 2>&1 &
    wait_for 15 gdbus introspect --system -d org.freedesktop.login1 -o /org/freedesktop/login1 ||
        die "fake logind did not start (log $UITEST_LOGS/logind-mock.log: $(tail -3 "$UITEST_LOGS/logind-mock.log" | tr '\n' ' ')): is python-dbusmock installed (python3-dbusmock on Ubuntu)? Run \`stage.sh tidyup --all\`, then \`stage.sh start\`"
fi
shell_js 'String("up")' >/dev/null 2>&1 && die "GNOME Shell is already running: run \`stage.sh tidyup --all\` first"

rt=/tmp/uitest/xdg; mkdir -p "$rt"; chmod 700 "$rt"
state_set XDG_RUNTIME_DIR "$rt"
state_set XDG_SESSION_TYPE wayland
state_set XDG_CURRENT_DESKTOP "${UITEST_XDG_CURRENT_DESKTOP:-GNOME}"
state_set LIBGL_ALWAYS_SOFTWARE 1
# the session bus (Ubuntu 26.04 has no dbus-launch; dbus-daemon prints its address, then its pid)
{ read -r addr; read -r bus_pid; } < <(dbus-daemon --session --fork --print-address --print-pid) || die "dbus-daemon did not start a session bus: check that dbus-daemon runs in this container"
state_set DBUS_SESSION_BUS_ADDRESS "$addr"

gnome-shell --headless --wayland --virtual-monitor "$screen" --unsafe-mode --wayland-display uitest-wl \
    >"$UITEST_LOGS/gnome-shell.log" 2>&1 &
state_set DESKTOP_PIDS "$! $bus_pid"
state_set WAYLAND_DISPLAY uitest-wl
wait_for 90 shell_js 'String("up")' || die "GNOME Shell did not come up in 90 s (log $UITEST_LOGS/gnome-shell.log: $(tail -5 "$UITEST_LOGS/gnome-shell.log" | tr '\n' ' ')): run \`stage.sh tidyup --all\`, then \`stage.sh start\` again"
# Wait for GNOME's startup animation to finish before touching the overview. During it GNOME keeps a transparent full-screen
# cover over everything to block input, and takes it away only when the animation completes. Hiding the overview straight after
# the shell answered cut the animation short on GNOME 51: the cover stayed up for good, and every click landed on it instead of
# the game (#128).
wait_for 60 shell_js 'if (Main.layoutManager._startingUp) throw new Error("starting"); String("up")' ||
    die "GNOME Shell did not finish its startup animation in 60 s: its input cover would block every click (log $UITEST_LOGS/gnome-shell.log: $(tail -5 "$UITEST_LOGS/gnome-shell.log" | tr '\n' ' '))"
# a new session opens the overview (and may show a welcome banner) over the windows
shell_js 'Main.overview.hide(); Main.messageTray._bannerBin.hide(); String("ok")' >/dev/null
# No hot corner: the injected pointer (uitest-shellinput) crossed the top-left corner on GNOME 51, which opened the overview, took
# the game's focus and stopped the pointer at x=0, so later keys and clicks went nowhere (#45). The game never uses that corner.
gsettings set org.gnome.desktop.interface enable-hot-corners false ||
    die "cannot turn off GNOME's hot corner (gsettings failed): the injected pointer would open the overview and take the game's focus"
# No key repeat: the game repeats a held key at the rate GNOME advertises, and at the 2 frames a second GNOME manages in software
# rendering the repeats reached the game in one bunch with the release, so the menu never moved and the keys test failed (#45)
gsettings set org.gnome.desktop.peripherals.keyboard repeat false ||
    die "cannot turn off GNOME's key repeat (gsettings failed): a held key would reach the game as a bunch of presses"

# XWayland: mutter makes the X socket and its auth file at start (the X server itself starts when the first X11 client connects)
wait_for 30 compgen -G "$rt/.mutter-Xwaylandauth.*" || die "no XWayland auth file in $rt: XWayland did not start (is the xwayland package installed?). Run \`stage.sh tidyup --all\`, then \`stage.sh start\`"
state_set XAUTHORITY "$(compgen -G "$rt/.mutter-Xwaylandauth.*" | head -1)"
state_set DISPLAY ":$(ls /tmp/.X11-unix | sed -n 's/^X//p' | sort -n | head -1)"
echo "started: $(gnome-shell --version), Wayland $WAYLAND_DISPLAY, XWayland $DISPLAY, screen $screen"
