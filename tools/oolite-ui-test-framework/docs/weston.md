# What the UI tests can and cannot test on weston

weston is the reference Wayland compositor. We run it in two environments: **weston-xwayland** (the game through XWayland) and
**weston-native** (the game as a native Wayland client). Both run weston's **VNC backend** (#53). This page says what that gives,
what is still out of reach, and why.

Every report also lists the gaps it actually hit, under **"What cannot be tested where"**. That table is built from the run's own results,
so a gap that is fixed disappears from it without anyone editing a list.

## Coverage (2026-12-08)

| Test | weston-xwayland | weston-native |
|---|---|---|
| game launches, window fits the screen, size as requested | ✅ | ✅ |
| has a frame, splash has no title bar | ✅ (X11 probe) | ✅ (scene graph) |
| game window centred, splash centred | ✅ | ➖ not applicable: weston places native windows at random |
| saved window size restored | ✅ | ✅ |
| gets keyboard focus | ✅ (X11 probe) | ✅ (protocol log) |
| title menu displayed (screenshot + OCR) | ✅ | ✅ (VNC screenshot) |
| keys move the menu, click a menu item | ✅ | ✅ |
| F12 full screen and back (both variants) | ✅ | ✅ (scene graph's fullscreen layer) |

✅ means the test runs there and its result counts. It does not mean it passes: see the latest report.

## How: a VNC client is the seat

weston's **headless backend** has no input devices, so its seat has no keyboard and no pointer: no window ever got keyboard focus,
keys on weston-xwayland worked only because XTEST put them straight into XWayland (with the pointer moved onto the game first), and
weston-native had no way in at all.

The **VNC backend** is just as headless, but each VNC client is a seat with a keyboard and a pointer. `uitest-vncinput`
(`docker/injectors/vnc/vncinput.py`) is that client. It reads the same commands as the other injectors (`fakeinput.py`) and also takes `shot PATH`,
a screenshot of the whole output, which is how weston-native gets screenshots. `keys = "vnc"` in `environments.toml` selects it.

- **Login.** weston's VNC needs TLS and a PAM user. The image has a self-signed certificate in `/etc/uitest/` and a password for root
  (the user weston runs as), both for this test image only. With a certificate, weston offers VeNCrypt with a username and password
  inside TLS, which Python's standard `ssl` module handles: no extra packages.
- **One connection per session.** weston removes a client's seat when the client leaves. `weston-desktop-shell` then fails on the
  vanished `wl_seat` global and weston quits, so every later connection is refused. The session connects the injector as soon as weston
  is up, before the game starts, and keeps it connected. The `fake_input_offered` and `key_repeat_off` checks ask that same injector,
  never a second client.
- **Key repeat** is off through `~/.config/weston.ini` (`[keyboard] repeat-rate=0`). wayland-info then prints no repeat rate at all,
  so `key_repeat_off` checks that the seat has a keyboard instead.
- **Focus on weston-native** comes from weston's protocol log: the session runs `weston-debug proto`, kept to its `wl_keyboard`
  enter and leave lines. The scene graph has no focus, but its surface IDs and PIDs match those lines.
- **Full screen on weston-native** is the scene graph's layer: desktop-shell keeps full-screen windows in layer `0xb0000000`, the rest
  in `0x50000000`.

## Dead ends, for the record

- **Apple Remote Desktop login (type 30) aborts weston** (weston 15.0.1, neatvnc 1.0.3): `crypto_derive_public_key` copies the prime
  into a key it never initialised, and GMP divides by zero. Not usable, and offered only without TLS.
- **RSA-AES login (types 5 and 129)** works, but encrypts the session with AES-EAX, which Python's `cryptography` does not have.
  VeNCrypt over TLS made it unnecessary.
- **weston's test plugin** (`weston_test` protocol) would have needed weston built from source in the image.

## Found along the way

- **weston goes idle after 300 s.** On the headless backend, injected input never reached weston, so it went idle 5 minutes in, and from
  then on every new window opened at (0,0). Fixed with `--idle-time=0` (#47), kept.
- **stock does not centre the window on weston** (+1472+92 on 3840x1080, every run); PR #774 does (+1248+148). That is the expected
  baseline, not a test problem.

## Related

- Issues: #47 (idle timeout, fixed), #53 (this VNC seat), #44 (screenshots on native sessions), #45 (window observation on
  native sessions), #46 (splash on native sessions).
- [LESSONS.md](../LESSONS.md): the weston rows in the environments table.
