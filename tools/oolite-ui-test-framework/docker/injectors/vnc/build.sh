#!/bin/bash
# keys = "vnc": uitest-vncinput is a client of weston's VNC backend (#53). That backend is headless, but each VNC client is a seat with
# a keyboard and a pointer, so keys, clicks and screenshots go through it. weston's VNC login needs TLS and a PAM user: a self-signed
# certificate made here (the weston environments' start commands name it), and a password for root, the user weston runs as. Both
# exist only in this throwaway test image. The test containers do not publish port 5900 or use the host network, so the VNC server can
# be reached only from this machine, through the container's own network, while a test runs.
# Run by Dockerfile.wayland from this folder; it must leave the binary in /usr/local/bin.
set -euo pipefail
pacman -S --noconfirm --needed neatvnc >/dev/null && pacman -Q neatvnc
mkdir -p /etc/uitest
openssl req -x509 -newkey rsa:2048 -nodes -days 3650 -subj /CN=uitest -keyout /etc/uitest/vnc-key.pem -out /etc/uitest/vnc-cert.pem 2>/dev/null
echo root:uitest | chpasswd
install -m 755 vncinput.py /usr/local/bin/uitest-vncinput
test -s /etc/uitest/vnc-cert.pem && python -c "import PIL"
test -x /usr/local/bin/uitest-vncinput
