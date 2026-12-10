# Arch Linux with GNOME Shell, for the `mutter-native` environment (#45): bare mutter has no way to list windows, GNOME Shell runs on
# the same mutter and adds org.gnome.Shell.Eval and the Screenshot API that the GNOME stages use. Arch is rolling: `pacman -Syu`
# brings the current GNOME, whatever the base snapshot. Plus what the stages need in a container: python-dbusmock (a fake logind
# for gnome-shell), sudo (the stages run as the user `player`; only the fake logind's system bus needs root) and python-xlib (the
# tests ask XWayland where the pointer is, xpointer.py, #128).
# Build context: this folder.
FROM archlinux:base-20251019.0.436919
RUN (pacman -Sy --noconfirm archlinux-keyring && pacman-key --init && pacman-key --populate archlinux \
     && pacman -Syu --noconfirm --needed gnome-shell xorg-xwayland libdecor mesa dbus python python-dbusmock python-pytest python-xlib sudo ttf-dejavu) \
    >/tmp/pacman.log 2>&1 || (tail -25 /tmp/pacman.log; false)
RUN useradd -m -s /bin/bash player && echo 'player ALL=(ALL) NOPASSWD: ALL' > /etc/sudoers.d/player && chmod 440 /etc/sudoers.d/player
# mutter (as player) makes XWayland's socket here
RUN mkdir -p /tmp/.X11-unix && chmod 1777 /tmp/.X11-unix
ENV UITEST_STAGES=/stages PATH=/stages/bin:$PATH LIBGL_ALWAYS_SOFTWARE=1
USER player
WORKDIR /home/player
