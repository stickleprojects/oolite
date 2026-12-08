# How to add a distribution

This guide adds a Linux distribution as a host for the tests, so the AppImage is tested on that distribution's libraries. It takes
one new Dockerfile, an `[images.*]` table and one environment that uses it, roughly an hour if you know the distribution's package
names.

New to a term here? See [Terms used in these guides](terms.md).

There are two ways to bring in a distribution:

- **An X11 image** (this guide): a container with an X server and a window manager. Use it to test the AppImage on another set of
  system libraries.
- **A full desktop** (a stage): the distribution's own desktop, as a player would have it, such as GNOME on Ubuntu. That is the
  `stages` kind; see [stages/README.md](../../stages/README.md).

## Steps

1. **Write the Dockerfile.** Copy the nearest existing one in `docker/` (Fedora for an RPM distribution, Ubuntu for a Debian-based
   one, Arch for Arch-based) to `docker/Dockerfile.<name>`. Pin the base image's tag, and install:

   | What | Why | Fedora package names, for comparison |
   |---|---|---|
   | an X server, plus Xorg's dummy driver | Xvfb for one screen; Xorg with the dummy driver for `--screens 2head` | `xorg-x11-server-Xvfb xorg-x11-server-Xorg xorg-x11-drv-dummy xorg-x11-xauth libxcvt` |
   | the X11 tools | the `x11` probe finds the window and sends keys with them | `xwininfo xprop xrandr xdotool` |
   | software OpenGL | the game renders without a GPU | `mesa-dri-drivers mesa-libGL mesa-libEGL` |
   | D-Bus | some window managers need a session bus | `dbus dbus-x11` |
   | OCR | the screen tests read the game's menus | `tesseract tesseract-langpack-eng python3-pillow dejavu-sans-fonts` |
   | Python | the tests run inside the container | `python3 python3-pytest python3-xlib` |
   | a window manager | any X11 window manager; openbox is the usual choice (see the note below) | `openbox` |

   End it with the same `ENV` line as the others:

        ENV LIBGL_ALWAYS_SOFTWARE=1 PYTHONPATH=/uitest PYTHONDONTWRITEBYTECODE=1

   > **Watch out: make a failed install fail the build.** Fedora's file does this with
   > `>/tmp/dnf.log 2>&1 || (tail -25 /tmp/dnf.log; false)`. The Debian and Ubuntu files pipe the install into `tail`, which hides
   > a misspelt package: the build succeeds and the image lacks it. Copy Fedora's pattern, whichever file you start from.
2. **Name the image.** Add to `environments.toml`, after the other `[images.*]` tables:

        [images.<name>]
        dockerfile = "docker/Dockerfile.<name>"
        tag = "oolite-uitest-<name>"
        os = "<Distribution> <version>"   # the desktop matrix's OS column

3. **Add an environment on it.** Copy `[env.openbox-fedora]` and change the name, `image` and `distro`. For another window
   manager, change `family` and `start` too, and add its `[families.*]` table if it has none, as in
   [How to add an X11 window manager](x11-window-manager.md).

   > **Why openbox is the usual choice.** Every image has openbox, so an openbox row on a new distribution differs from the
   > Arch openbox row only in the distribution. A failure that shows there is about the AppImage on that distribution's
   > libraries, not about the window manager. Any other window manager works too, and you can add several to one image; compare
   > each with the same window manager on another image where one exists.
4. **Check the file.** `./uitest.py --list` shows the new environment. If a table is wrong, it stops with a
   `RegistryError` naming the table and the problem, e.g. `env.icewm: needs a start command`, on the last line of a Python traceback.
5. **Run it.** `./uitest.py run <label>:/path/Oolite.AppImage --env <environment> --runs 1 --toggle`. The first run builds the
   image (1-2 GB, a few minutes); its build log goes into the results folder. A new file in `docker/` also makes every other image
   rebuild on its next run, because each image's hash covers the whole folder.

## Check it worked

- The report's desktop matrix has a row whose OS column names the new distribution.
- Every test that passes on the same window manager on another image (`openbox` on Arch, for openbox) passes on the new row. A
  difference is a finding about the AppImage on that distribution: the usual causes are a library the AppImage expects from the
  host, or one it bundles that clashes with the host's.

## Worked example: Fedora 44 (#74)

Fedora was added this way in #74 (PR #77), to test the AppImage on a distribution that keeps its libraries in `/usr/lib64`. The
change was three files:

- `docker/Dockerfile.fedora`: `FROM fedora:44`, one `dnf -y install --setopt=install_weak_deps=False` with the packages in the table
  above, and the `ENV` line.
- `environments.toml`: the image,

        [images.fedora]
        dockerfile = "docker/Dockerfile.fedora"
        tag = "oolite-uitest-fedora"
        os = "Fedora 44"

  and the environment,

        [env.openbox-fedora]
        family = "openbox"
        session = "X11"
        image = "fedora"
        kind = "x11"
        start = ["openbox"]
        probes = ["x11"]
        distro = "Fedora 44"

  (In #74 the table also had openbox's `version_cmd` and `version_re`; since #121 it takes them from `[families.openbox]`.)

- the `distro` key itself, which was new then: it puts the distribution in the report's rows.

The release AppImage then passed 2/2 (PASS) on Fedora with `--toggle`, with all 20 tests of the time measured. Ubuntu 26.04 was added
in the same PR the same way.

---
Last checked against the framework: 2026-12-08.
