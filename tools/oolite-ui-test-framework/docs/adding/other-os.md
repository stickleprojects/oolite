# Windows and macOS: what testing them would take

The UI tests run on Linux only. This page explains why, which parts would carry over to Windows or macOS, and which would have to be
written new. It is not a step-by-step guide: nobody has done this yet, so the work below is an estimate.

New to a term here? See [Terms used in these guides](terms.md).

## Why it is Linux only

Each test needs four things from the system around the game, and the framework gets all four from Linux:

| What | How it is done on Linux |
|---|---|
| a desktop to run in, started fresh for each environment | a Docker container with an X server or a headless Wayland compositor |
| a way to see the window: where it is, its title bar, focus and full-screen state | the X11 tools, or the compositor's own interface (the probes) |
| a way to send keys and clicks | XTEST, or a Wayland injector (`docker/injectors/<keys mode>/`) |
| screenshots of the window | python-xlib, grim, KWin's or weston's own method |

None of these exist on Windows or macOS in the same form. Docker there runs Linux containers, not a Windows or macOS desktop.

## What carries over

- **The tests themselves** (`tests/ui/`): they ask the session for observations, keys and screenshots, and never call a Linux tool
  directly. A splash window without a title bar, a centred game window and F12 returning to a window mean the same on every system.
- **Judging and reporting**: `pass_fail.py`, the raw result lines, the report and the desktop matrix only see `Obs` values and
  outcomes. A Windows row would be one more row.
- **The OCR screen checks**, once a screenshot exists.

## What would be new

| Piece | Windows | macOS |
|---|---|---|
| a fresh desktop per run | a virtual machine, or a CI runner (GitHub's `windows-latest` has a desktop session) | a CI runner (`macos-latest`); macOS cannot run in a container |
| the probe | the Win32 API (`EnumWindows`, `GetWindowRect`, `GetWindowLong` for the title bar style, `GetForegroundWindow`) | the Quartz window list (`CGWindowListCopyWindowInfo`) for position; the Accessibility API for title bar, focus and full-screen state |
| keys and clicks | `SendInput` | `CGEventPost`, which needs the Accessibility permission granted to the test runner |
| screenshots | `BitBlt` or `PrintWindow` on the window | `CGWindowListCreateImage`, which needs the Screen Recording permission |
| the build under test | the Windows installer or zip, not an AppImage | the `.app` bundle |

The framework already has a place for each piece: a probe and a backend as one module in `probes/` (the `Plugin` contract in `probes/common.py`, #111), an input path like `fakeinput.py`,
and an environment kind in `registry.py` that starts no container (`host` is the nearest existing kind, since it also tests a
desktop the framework did not start). `hostrun.py` would need to launch the Windows or macOS build instead of an AppImage.

## Where to start

Write the probe first, and test it by hand against the game on a real Windows or macOS desktop: it is the piece every other one
depends on, and it shows early whether the system reports what the checks need, such as whether a window has a title bar. Host mode
is the nearest existing path, but it still launches an AppImage and reads the desktop with Linux tools, so it does not run on
Windows or macOS as it is.

---
Last checked against the framework: 2026-12-08.
