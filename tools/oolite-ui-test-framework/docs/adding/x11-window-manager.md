# How to add an X11 window manager

This guide adds an X11 window manager, such as IceWM, to the tests. It takes one package name and two tables in
`environments.toml`, roughly half an hour including the first run. No code changes: the X11 tools that watch the window and send
keys work the same under any X11 window manager.

New to a term here? See [Terms used in these guides](terms.md).

## Before you start

- The window manager must be packaged for the image's distribution. The X11 images are `arch` (Arch), `debian` (Debian 12), `fedora`
  (Fedora 44) and `ubuntu` (Ubuntu 26.04); `[images.*]` in `environments.toml` names each one's Dockerfile.
- If it is not packaged for any of them, add an image first: see [How to add a distribution](distro.md).

## Steps

1. **Install it in the image.** Add the package to the image's Dockerfile. On `arch`, that is the `pacman -Syu ... marco xfwm4
   openbox muffin` line of `docker/Dockerfile.arch`. The image rebuilds by itself on the next run: uitest labels each image with a
   hash of its Dockerfile and of every file in `docker/`, and rebuilds an image whose hash has changed.

   > **Watch out: check the build log if the run stops early.** A package name pacman does not know fails the image build.
   > uitest prints the build log's path when the build starts; the log is in the results folder. The Debian and Ubuntu images do not fail like this: there a misspelt
   > package gives an image without it (see [How to add a distribution](distro.md)).
2. **Describe it.** Add two tables to `environments.toml`. The first names the window manager's family, after the other
   `[families.*]` tables:

        [families.<name>]
        name = "<Name>"                      # what the report calls it, e.g. "IceWM"
        detect = ["<name>"]                  # host mode: recognises it on a live desktop by its window manager's name
        version_cmd = "<command> --version"  # the version shown in the report

   The second is the environment, next to the other X11 window managers:

        [env.<name>]
        family = "<name>"            # the [families.<name>] table; groups environments of one window manager (e.g. the three openbox ones)
        session = "X11"
        image = "arch"
        kind = "x11"                 # uitest starts an X server, then the start commands
        start = ["<command>"]        # starts the window manager and keeps running
        probes = ["x11"]

   The environment takes its version command from the family. The header comment of `environments.toml` documents every other
   key. Most window managers need none of them.
3. **Check the file.** `./uitest.py --list` shows the new environment. If a table is wrong, it stops with a
   `RegistryError` naming the table and the problem, e.g. `env.icewm: needs a start command`, on the last line of a Python traceback.
   A forgotten family table gives `env.icewm: family 'icewm' has no [families.icewm] table`, followed by one to copy.
4. **Run it.** `./uitest.py run <label>:/path/Oolite.AppImage --env <name> --runs 1 --toggle`.

## Check it worked

- The report's desktop matrix has a row for the window manager, with the family's `name` and its version.
- The precondition tests pass: they check that the X server came up and that keys and clicks reach it.
- If the matrix shows a failure, compare with `--env openbox` on the same AppImage. A check that passes on openbox and fails on the
  new window manager is a finding about that window manager, which is what the tests are for.

## Worked example: IceWM

IceWM is not one of the tested window managers. It was added this way to check this guide, then taken out again.

1. In `docker/Dockerfile.arch`, `icewm` added to the window-manager line:

        RUN pacman -Syu --noconfirm --needed marco xfwm4 openbox muffin icewm >/tmp/wm.log 2>&1 || (tail -25 /tmp/wm.log; false)

2. In `environments.toml`, after `[families.openbox]`:

        [families.icewm]
        name = "IceWM"
        detect = ["icewm"]
        version_cmd = "icewm --version"

   and after `[env.openbox]`:

        [env.icewm]
        family = "icewm"
        session = "X11"
        image = "arch"
        kind = "x11"
        start = ["icewm"]
        probes = ["x11"]

3. `./uitest.py --list` showed it:

        icewm                icewm    X11             x11      image=arch

4. `./uitest.py run rel264:/path/Oolite-1.93.1-264-deployment-x86_64.AppImage --env icewm --runs 1 --toggle`. The Arch image
   rebuilt first (about 2 minutes), then the tests took 1 min 21 s.

Every check passed on the first try, with no other change. (This run was before `[families.*]` tables existed (#121), when the
report capitalised the family's key, hence "Icewm". With the table above, the row says "IceWM 4.1.0".)

| OS | Window manager | Session | prereqs | launch | renders | no title bar | centred | title bar | centred | focus | size | keys | click | F12 | F12 big |
|---|---|---|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|
| Arch | Icewm 4.1.0 | X11 | 1/1 ✅ | 1/1 ✅ | 1/1 ✅ | 1/1 ✅ | 1/1 ✅ | 1/1 ✅ | 1/1 ✅ | 1/1 ✅ | 1/1 ✅ | 1/1 ✅ | 1/1 ✅ | 1/1 ✅ | 1/1 ✅ |

For a real addition, run 3 runs or more before trusting a pass: one run shows that everything works, not that it works every
time.

---
Last checked against the framework: 2026-12-08.
