# Ubuntu 26.04 with the standard desktop package set, as a player who installed Ubuntu Desktop has it (ubuntu-desktop: GNOME 50,
# libdecor and its GTK plugin, XWayland ...). Plus what the stages need in a container: python3-dbusmock (a fake logind for
# gnome-shell), sudo (the stages run as the user `player`; only the fake logind's system bus needs root).
# Large (about 5 GB). Build context: this folder.
FROM ubuntu:26.04
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y ubuntu-desktop python3-dbusmock sudo && rm -rf /var/lib/apt/lists/*
# pytest: the framework's tests run in this image for the kind "stages" environments (environments.toml); python3-xlib: they ask XWayland
# where the pointer is (xpointer.py, #128). Its own layer, so adding
# it did not rebuild the desktop layer above.
RUN apt-get update && apt-get install -y python3-pytest python3-xlib && rm -rf /var/lib/apt/lists/*
# VARIANT=noplugins: the same desktop without libdecor's plugins, as on a host where they are not installed (#98). On such a host
# a game that relies on the host's plugins gets no title bar on GNOME Wayland (#75). Last of the package layers, so both images
# share the ones above. The check makes the build fail if a plugin is still there.
ARG VARIANT=""
RUN if [ "$VARIANT" = noplugins ]; then apt-get remove -y 'libdecor-0-plugin-1-*' && rm -rf /var/lib/apt/lists/* \
      && ! ls /usr/lib/*/libdecor/plugins-1/*.so 2>/dev/null; \
    elif [ -n "$VARIANT" ]; then echo "unknown VARIANT '$VARIANT': this Dockerfile knows noplugins" >&2; exit 1; fi
RUN useradd -m -s /bin/bash player && echo 'player ALL=(ALL) NOPASSWD: ALL' > /etc/sudoers.d/player && chmod 440 /etc/sudoers.d/player
# mutter (as player) makes XWayland's socket here
RUN mkdir -p /tmp/.X11-unix && chmod 1777 /tmp/.X11-unix
ENV UITEST_STAGES=/stages PATH=/stages/bin:$PATH
USER player
WORKDIR /home/player
