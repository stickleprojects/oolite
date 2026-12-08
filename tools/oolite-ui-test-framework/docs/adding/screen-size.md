# How to run the tests at another screen size

This guide runs the UI tests at a screen size the defaults do not use, such as 2560x1440. No file needs editing: the size is a
command-line option.

New to a term here? See [Terms used in these guides](terms.md).

## Steps

1. Pick the sizes. Each one is `WxH` (any width and height), or `2head` for two 1920x1080 monitors side by side.
2. Pass them to `--screens`, comma separated:

        ./uitest.py run rel264:/path/Oolite.AppImage --env openbox --screens 2560x1440 --runs 3 --toggle

   For an unattended run, set `X11_SCREENS` and `WAYLAND_SCREENS` instead (see the README's unattended runs section).
3. Read the report. The desktop matrix has one row per environment, with the runs of every screen size added together, so 3 runs at
   two sizes show as `6/6`. To see one size on its own, look at **Runs with every measured criterion passing**, which has a row
   per environment and screen size. Every line of the raw file records its screen size
   (`screen=`), so a matrix split by size could later be remade from existing raw files with `--report-only`, without rerunning. Raw files from before
   December 2026 have no `screen=` on their `TEST` lines.

## What the size changes in each kind of environment

| Kind | What `--screens` sets |
|---|---|
| `x11` | the Xvfb screen; `2head` starts Xorg with two dummy monitors instead |
| `wayland` | `{w}` and `{h}` in the environment's `start` commands and `files` (each compositor's own option for its output size) |
| `stages` | `UITEST_SCREEN`, which the stage's `start.sh` passes to the desktop (GNOME: `--virtual-monitor`) |
| `host` | nothing: it is your own desktop, at whatever size it is |

## Limits

- **`2head` gives two monitors on X11 only.** The headless compositors have one output, so there `2head` is one 3840x1080 output,
  the same as `--screens 3840x1080`.
- **Scaling is not a screen size.** A HiDPI desktop at 150% is a compositor setting, not a size. Each compositor sets it differently
  (sway: `output * scale 1.5` in its config; GNOME: a mutter setting), so it would be a new environment, not a `--screens` value.
- **Time grows with every size.** Each environment runs once per size, so two sizes take twice as long.

## Worked example: openbox at 2560x1440

    ./uitest.py run rel264:/path/Oolite-1.93.1-264-deployment-x86_64.AppImage --env openbox --screens 1920x1080,2560x1440 --runs 1 --toggle --name openbox-two-sizes

The 1.93.1-264 release AppImage on openbox, at the common 1920x1080 and at 2560x1440, 1 run each. It took about 5 minutes
(1 min 22 s of tests per size, plus starting each container).

The desktop matrix adds the two sizes together:

| OS | Window manager | Session | prereqs | launch | renders | no title bar | centred | title bar | centred | focus | size | keys | click | F12 | F12 big |
|---|---|---|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|
| Arch | Openbox 3.6.1 | X11 | 2/2 ✅ | 2/2 ✅ | 2/2 ✅ | 2/2 ✅ | 2/2 ✅ | 2/2 ✅ | 2/2 ✅ | 2/2 ✅ | 2/2 ✅ | 2/2 ✅ | 2/2 ✅ | 2/2 ✅ | 2/2 ✅ |

**Runs with every measured criterion passing** has one row per size:

| WM / compositor | screen | rel264 |
|---|---|---|
| openbox | 1920x1080 | 1/1 (PASS) |
| openbox | 2560x1440 | 1/1 (PASS) |

The raw file shows the size reached the game. Each `RESULT` line records the monitor and where the game window was centred on it:

    RESULT wm=openbox build=rel264 screen=1920x1080 ... client=1280x720+320+180 ... mon=1920x1080+0+0
    RESULT wm=openbox build=rel264 screen=2560x1440 ... client=1280x720+640+360 ... mon=2560x1440+0+0

All 21 `TEST` lines of each size carry its `screen=`.

---
Last checked against the framework: 2026-12-08.
