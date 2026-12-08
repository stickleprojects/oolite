# Docker images

One Dockerfile per family of environments: `Dockerfile.arch`, `Dockerfile.debian`, `Dockerfile.wayland`. Each image has python3,
pytest, python-xlib, tesseract and Pillow, plus that family's window managers or compositors. Which environment uses which image is
set by `image =` in `../environments.toml`.

`uitest` builds an image the first time it is needed and tags it `oolite-uitest-<name>`. To build one by hand, from
`tools/oolite-ui-test-framework/`:

    docker build -f docker/Dockerfile.debian -t oolite-uitest-debian .

Also here: `injectors/`, one folder per keys mode (#121). Each holds its source and a `build.sh` that `Dockerfile.wayland` runs to install the binary the probe plugin names: `fakeinput/` (`uitest-fakeinput`, keys and the mouse through KWin's fake-input protocol), `virtual/` (`uitest-wlrinput`, the same for sway through the standard virtual-keyboard and virtual-pointer protocols, with `virtual-keyboard-unstable-v1.xml` from wlroots 0.19.0, which no Arch package ships) and `vnc/` (`uitest-vncinput`, a client of weston's VNC backend). Adding an injector is adding a folder, as in [How to add a Wayland compositor](../docs/adding/wayland-compositor.md).

`run-ocr-tests.sh [image]` runs the OCR tests inside an image.
