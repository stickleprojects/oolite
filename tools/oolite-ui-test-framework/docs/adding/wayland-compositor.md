# How to add a Wayland compositor

This guide adds a Wayland compositor, such as labwc or Hyprland, to the tests. It comes in two parts of very different size:

| Part | What it tests | Work |
|---|---|---|
| 1. the XWayland session | the game as an X11 program on the compositor's desktop | configuration, roughly an hour |
| 2. the native Wayland session | the game talking to the compositor directly, where the libdecor bugs show | code, roughly a few days |

Part 2 is bigger because Wayland has no common way for one program to ask where another's window is, or to send it keys. Each
compositor offers its own way, and the tests need a small adapter for it.

Do Part 1 first: it proves the compositor runs in the container before you write any code.

New to a term here? See [Terms used in these guides](terms.md).

## Part 1: the XWayland session

1. **Install it.** Add the package to `docker/Dockerfile.wayland`. Every headless compositor runs in this one Arch image.
2. **Describe it.** Add a table to `environments.toml`, next to the other compositors:

        [env.<name>-xwayland]
        family = "<name>"
        session = "XWayland"
        image = "wayland"
        kind = "wayland"
        start = ["<command that starts it headless at {w}x{h}>"]
        version_cmd = "<name> --version"
        version_re = "[0-9][0-9.]+"
        probes = ["x11"]

   The `start` command must do three things:
   - run the compositor **headless** (no monitor);
   - give it **one output of `{w}`x`{h}`**: uitest replaces `{w}` and `{h}` with the screen size. If the compositor reads its size
     from a config file, write the file with `files`, which replaces them too (see `[env.sway-xwayland]` below);
   - turn **XWayland on**.

   Two more keys you may need:
   - `ready_socket`: uitest waits for the compositor's Wayland socket, named `wl0`. If the compositor picks its own name, put that
     name here and link it to `wl0` in `post_start`, as sway does below.
   - `env`: settings the compositor reads from environment variables, such as `WLR_BACKENDS = "headless"` for a wlroots compositor.
3. **Run it.** `./uitest.py run <label>:/path/Oolite.AppImage --env <name>-xwayland --runs 1 --toggle`.
4. **Read the precondition tests first.** The X11 tools see the game through XWayland, so the window checks usually work straight
   away.

> **Watch out: keys.** Some compositors do not pass X11's fake key presses (XTEST) on to the game. Then the keys and click checks
> fail although the game is fine. Such a compositor needs a key injector of its own, as in Part 2: KWin uses `keys = "fakeinput"`
> and weston `keys = "vnc"`.

## Part 2: the native Wayland session

The environment table is a copy of Part 1's with `session = "Wayland native"`. Without an X server, three pieces the X11 tools
provided in Part 1 have to come from the compositor instead.

### First, find out what the compositor offers

This decides how much code you write. Start the compositor in the image and run `wayland-info`, which lists its protocols.

- **Keys:** look for `zwp_virtual_keyboard_manager_v1` and `zwlr_virtual_pointer_manager_v1`. wlroots compositors usually offer
  both. If it has both, set `keys = "virtual"` and the existing injector, `uitest-wlrinput`, works unchanged.
- **Window position:** look for a way to list windows with their position and size. sway has a command (`swaymsg -t get_tree`),
  KWin has D-Bus scripting, GNOME Shell runs JavaScript, and weston has a debug dump. The `wlr-foreign-toplevel-management`
  protocol is not enough on its own: it gives titles, focus and full-screen state, but no positions, so the centring checks would
  be ❓.
- **Screenshots:** if it offers `zwlr_screencopy_manager_v1`, `grim` takes them. Otherwise use the compositor's own method.

### Then write the pieces it lacks

**The probe** reports what the window looks like.
- Write a `Probe` class in `src/oolite_ui_test_framework/window_probes.py`. Its `observe()` returns an `Obs` with the window's
  position, title bar, focus and full-screen state.
- Register its name in `make_probe` (same file) and in `PROBES` in `registry.py`. Add it to `WINDOW_PROBES` too if it reports
  the window's size and full-screen state: the F12 checks need both.
- Test its parser on a saved sample of the compositor's real output, as `tests/test_window_probes.py` does for sway. Then the
  parser is tested without starting the compositor.

**The backend** finds the window and takes its screenshots.
- Subclass `KWinBackend` in `window_probes.py` and give it a capture function, such as `grim_capture`.
- Pick it in `Session.start` in `session.py`, by the probe's name.

**The key injector** is needed only if `keys = "virtual"` does not work.
- It is a program that reads one command per line (`press 28`, `move 100 200`, `click`) and answers `ok`. The full list is at the
  top of `docker/wlrinput.c`.
- Build it in `docker/Dockerfile.wayland` and add its `keys` name to `BINARIES` in `fakeinput.py`.

> **Watch out: the first key.** A new fake keyboard can lose its first key press while the compositor sets it up. `uitest-wlrinput`
> taps Shift when it starts for this reason; a new injector needs the same. Also turn key repeat off in the compositor's settings,
> or one held key counts as several.

## Check it worked

- The precondition tests pass in both sessions.
- In the native session, no check shows ❓. A ❓ means a piece above does not answer that check yet; the report's **What cannot be
  tested where** section says which.

## Worked example: sway (#44)

### Part 1

sway's XWayland session needed configuration only:

    [env.sway-xwayland]
    family = "sway"
    session = "XWayland"
    image = "wayland"
    kind = "wayland"
    start = ["sway -c /tmp/sway.conf"]
    ready_socket = "wayland-1"
    post_start = ["ln -sf $XDG_RUNTIME_DIR/wayland-1 $XDG_RUNTIME_DIR/wl0"]
    files = { "/tmp/sway.conf" = "output * resolution {w}x{h}\nxwayland enable\nfor_window [shell=\".*\"] floating enable\n" }
    env = { WLR_BACKENDS = "headless", WLR_RENDERER = "pixman", WLR_LIBINPUT_NO_DEVICES = "1" }
    version_cmd = "sway --version"
    version_re = "[0-9][0-9.]+"
    probes = ["sway:framed,focused", "x11"]

- sway names its own socket `wayland-1`, so `post_start` links it to `wl0`.
- `floating enable`: sway tiles by default and stretches every window to fill the output, so the game would never get the size
  it asks for.
- The probes line takes the title bar and focus from sway (`sway:framed,focused`), and everything else from the X11 tools.

### Part 2

sway offers the virtual keyboard and pointer, and screenshots through `grim`. Its window list
(`swaymsg -t get_tree`) was already read by `SwayProbe` for Part 1, so the probe was done. #44 (PR #58) added the rest:

- **Backend:** `SwayBackend` subclasses `KWinBackend` with `grim_capture` for screenshots. `Session.start` picks it for a native
  Wayland environment with the `sway` probe.
- **Key injector:** `docker/wlrinput.c`, built as `uitest-wlrinput`, the `"virtual"` entry in `fakeinput.BINARIES`. It speaks the
  same commands as KWin's injector.
- **Two fixes the first runs found:** keys failed in run 1 only, because the first key was lost (the Shift tap above), and key
  repeat had to be turned off with `input type:keyboard repeat_rate 0` in `sway.conf`.

The native environment then became the Part 1 table with these lines changed:

    [env.sway-native]
    session = "Wayland native"
    files = { "/tmp/sway.conf" = "output * resolution {w}x{h}\nxwayland enable\nfor_window [shell=\".*\"] floating enable\ninput type:keyboard repeat_rate 0\n" }
    probes = ["sway"]
    keys = "virtual"

Checked then on sway-native, 3 runs with `--toggle`: the title menu, keys, clicks and F12, all 3/3 (PASS).

---
Last checked against the framework: 2026-12-08.
