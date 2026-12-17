# UI tests: what we learnt, and the tweaks that made them reliable

A running list of the investigations behind the UI tests: what went wrong, why, and what changed. Read it before "fixing" something
that looks odd in the framework, because most odd-looking choices are here for a reason.

**Keep it updated.** When an investigation finds a cause, or a change works around an environment quirk, add an entry in the same PR:
symptom, cause, fix, and where (PR / issue). Open questions go under [Still open](#still-open) and move up when they are settled.

## Environments: compositor and window manager quirks

| Symptom | Cause | Fix | Where |
|---|---|---|---|
| weston-xwayland: game window at (0,0) "about 1 run in 5" | weston's default idle timeout (300 s). Injected input goes to XWayland, not weston, so weston went idle 5 minutes in and every later window opened at (0,0). Both builds; the "1 in 5" was the 5th run starting after 5 minutes | `weston --idle-time=0` on both weston environments (verified 2026-10-29: 10 runs each, stock and pr774, none at (0,0)) | #47 |
| sway: clicks select the wrong menu rows (rows 3 and 5 never) | sway tiles: it stretched the 1280x720 window to 3836x1053, and the game still maps the pointer with the size it asked for. The stock build does the same, so not a #774 regression | sway floats every window (`for_window [shell=".*"] floating enable`), so the game gets the size it asks for | #42, #51 |
| sway: keys missed, held keys and clicks needed about 1 s | Software rendering (llvmpipe) at 3836x1053: about 1 fps tiled, 5 fps floating at 1280x720. A press shorter than a frame is never seen | Floating (above); `press_until` taps longer when a tap is ignored | #42, #48 |
| A desktop that resizes the window would fail clicks for an unclear reason | as above | Precondition `window_size_as_requested`: its own test, and checked before every click | #42 |
| kwin: crashes on screenshots / exits at start headless | KWin needs a render device (KDE bug 527906, WONTFIX) | `/dev/udmabuf` passed in (`devices`), no GPU needed; precondition `render_device` (on the host: `sudo modprobe udmabuf`) | #37 |
| kwin-xwayland: screenshots black, so render/menu/F12 failed | The compositor hands out a black window until the first frame is presented | Look again for up to 10 s (`RENDER_WAIT`); later the ScreenShot2 path | #4 |
| headless KWin: XTEST clicks and keys never reach the game | Headless KWin ignores XTEST | KWin's fake-input protocol (`uitest-fakeinput`), started with `KWIN_WAYLAND_NO_PERMISSION_CHECKS=1`; precondition `fake_input_offered` | #30, #28 |
| kwin-native: no screenshots | No X display | KWin ScreenShot2 over D-Bus, cropped to the game's client area | #37 |
| kwin-native: splash never observed, `splash_centred` NOT MEASURABLE | The only probe there is KWin, and a KWin script round trip costs about 0.7 s, so it was not "cheap" and the 0.5 s startup sampling skipped it: nothing was sampled until the final observation (no splash, no post sample, always the full 14 s wait) | A watcher script stays loaded for the session and reports the oolite window on `windowAdded`/`windowRemoved` and on geometry, focus and full-screen changes; the sampling reads its latest report from the dbus-monitor log (`KWinProbe.quick_observe`). kwin-native: splash 768x768 centred, 2/2; startup settles in about 6 s | #46 |
| kwin-native: keys test failed about 2 in 5 (the menu ran past the row) | KWin advertised key repeat (25/s after 600 ms), so the game repeated a held key itself | `kcminputrc` with `KeyRepeat=nothing`; precondition `key_repeat_off` reads the advertised rate with `wayland-info` | #39 |
| X11 / XWayland: one held key became many presses (F12 toggled about 10 times) | X autorepeat | Autorepeat off in every session (and on the host for a host run); precondition `key_repeat_off` | #26 |
| weston (headless): `gets_focus` NOT MEASURABLE | Headless weston has no keyboard, so it never activates a window: in a running weston-xwayland `_NET_ACTIVE_WINDOW` stayed `0x0` and the X input focus was PointerRoot (`1`). Not a detection bug | Superseded by #53: weston runs its VNC backend, whose VNC client (`uitest-vncinput`) is a seat with a keyboard, so weston activates the game. `focus_na` removed | #45, #53 |
| weston-xwayland: keys test failed in run 1 only (3 stock runs in a row) | With PointerRoot focus, keys went to the window under the pointer; in run 1 the pointer was not on the game yet | Stopgap `keys_follow_pointer` (pointer to the game before each key), removed by #53: the keys now go through the VNC seat to the focused window | #47, #53 |
| weston VNC (#53): every VNC connection refused after the first test, while the game still ran | Each VNC client is a seat, removed when the client leaves. The `fake_input_offered` check opened a second, short-lived client; when it left, `weston-desktop-shell` failed on the vanished `wl_seat` global ("global wl_seat is unavailable") and weston quit | One injector per session, connected as soon as weston is up, before the game; both checks ask that injector (`ping`) instead of starting another client | #53 |
| weston VNC (#53): `key_repeat_off` said the seat had no keyboard | With `[keyboard] repeat-rate=0` in weston.ini, wayland-info prints only the repeat delay, no rate line; the check had taken a missing rate line to mean no keyboard | For `keys = vnc` the check looks for `keyboard` in the seat's capabilities; a missing rate line is repeat off, as elsewhere | #53 |
| weston VNC (#53): weston aborted (exit 134) as soon as a client picked the Apple Remote Desktop login | neatvnc 1.0.3 `crypto_derive_public_key` copies the DH prime into a key it never `mpz_init`s, and GMP divides by zero | Use VeNCrypt (username and password inside TLS, Python's `ssl`): weston started with `--vnc-tls-cert`/`--vnc-tls-key`, from a test-only certificate in the image | #53 |
| F12 not tested on any native Wayland session | The F12 tests were gated on an X11 probe, from when F12 was judged by window size. Since #42 it is judged by full-screen state, which the KWin and sway probes report too | Gate `needs_window_probe` (X11, KWin or sway). kwin-native: both F12 tests pass 3/3 (1280x720 -> 3840x1080 -> 1280x720). sway-, mutter- and weston-native set `keys_na`: they have no way to inject keys (no X server, no fake-input), which the old gate had hidden | #43 |
| A partial run with only the F12 tests reported `centred` failing | Both F12 tests share one record per run, so the RESULT line took the oversized-window launch's geometry. The TEST lines were right | Recorded | #55 |
| sway-native: no keys, clicks or screenshots | No X server for XTEST or for the X11 grab | `uitest-wlrinput` (`docker/injectors/virtual/wlrinput.c`), the standard virtual-keyboard and virtual-pointer protocols, `keys = "virtual"`; screenshots with `grim` cropped to the client area from sway's tree (`window_rect`); `repeat_rate 0` for the virtual keyboard. Verified 3 runs: title menu, keys, clicks and F12 pass | #44 |
| sway-native: keys test failed in run 1 only ("the game logged no key presses") | The first key from a new virtual keyboard makes it the seat's keyboard and sends the game its keymap; that key was lost. Later runs reuse the running injector | `uitest-wlrinput` taps Shift once when it starts | #44 |
| sway-native: F12 with a saved window larger than the screen fails `centred` in run 1 only | Not known. The window is 4096x1336 in every run; sway's tree after the round trip reports 4100x1338 in run 1 and 3844x1082 later | Open | #57 |
| stages (#80): `gnome-shell` never answers on the session bus, `dbus-launch: command not found` | Ubuntu 26.04 has no `dbus-launch` (it is in `dbus-x11`, which `ubuntu-desktop` does not pull in) | `dbus-daemon --session --fork --print-address --print-pid` gives the address and pid | #80 |
| stages (#80): `org.gnome.Shell.Eval '"up"'` fails with `ReferenceError: up is not defined` | A bare string literal is not accepted as the script's value | Evaluate `String("up")` | #80 |
| stages (#80): observe prints `TypeError: w.get_maximized is not a function` | GNOME 50 / mutter 50 has `is_maximized()` (and `get_maximize_flags()`), not `get_maximized()` | `w.is_maximized()` | #80 |
| stages (#80): Eval results come back with escaped quotes, so `"game":true` is never found | GNOME 50 JSON-encodes the returned string once more: `(true, '"{\\"a\\":1}"')` | `shell_js` decodes it with `json.loads` when the value is quoted | #80 |
| stages (#80): `player` cannot write to the mounted `/out` (NTFS host) | NTFS ignores `chmod`: the folder stays 755 and owned by the host uid, which is not `player` (1001) | The stages write to `/tmp/res`; root copies it into `/out` at the end and chowns it to the host user | #80 |
| stages (#80): `observe.sh --wait 0` always said "no game window", even with the game up | `wait_for` decremented its counter before the first try, so 0 seconds meant no look at all | `wait_for` always tries once (`wait_for 0` = one check) | #80 step 2a |
| `uitest run --tests ...,splash_has_no_frame`: "fails on: nothing", but the splash check never ran | The test had been renamed (`splash_has_no_title_bar`); `--tests` becomes `pytest -k`, which drops a name that matches nothing without a word | `--tests` now refuses a name that is not a test in tests/ui and lists the real ones | #94 |
| GNOME Wayland, 1.93.1-264 with libdecor-rs swapped for the C libdecor 0.2.5: splash and F12 pass 3/3, so it looked like a fix | quick-sharun's `bin/05-fix-gnome-csd.hook` sets `LIBDECOR_PLUGIN_DIR` to the host's plugin folder on GNOME Wayland, so the game loaded the host's GTK decoration plugin (and GTK with it). On `gnome-wayland-native-noplugins` the same build draws no title bar at all (0/3) and F12 fails | The no-plugins environment (#98); a C libdecor build passes only if it bundles its own plugin. Proves the cause (libdecor-rs), not a shippable fix | #98, OoliteProject/oolite#793 |
| #98: `decor_plugin=` and `host_gtk=` never appeared in a Docker run's RESULT lines | The probe was called in `scenarios.record`, which only host mode uses; the pytest plugin calls `run_startup` | The probe runs at the end of `run_startup`, so every path records it; a test checks that `run_startup` carries the fields | #98 |
| GNOME stages: every test failed in setup with `PermissionError: '/app/root'`; the same AppImage passed on weston | Each run copies the AppImage's folder (game data may sit beside it). That folder also held an extracted AppImage tree (mode 700). The stages copy as `player`, another user; the other images could read it, so only GNOME failed | `uitest` refuses, before Docker starts, an AppImage folder with anything other users cannot read, names the entries and says to give the AppImage a folder of its own | #98 |
| splash title-bar check (#94): FAIL 0/3 on kwin-xwayland, kwin-native, sway-xwayland, sway-native, with a splash frame of exactly 768x768 (its content size) | The check used the probes' own flags: KWin's `noBorder` and sway's border width said framed; and the X11 probe's flag only means reparented (openbox and xfwm4 reparent a borderless window too) | Decide by geometry wherever the probe gives both the outer window and the client area; flags only as a fallback. Rerun: PASS 3/3 on all four | #94 |
| splash title-bar check (#94): FAIL 0/3 on weston-xwayland, splash frame 832x832 around 768x768 content | weston's X window manager puts a window that asks for no decorations (`_MOTIF_WM_HINTS`) in a frame `theme->margin` = 32 px larger on every side and paints only a drop shadow there (xwayland/window-manager.c, "shadow"; shared/cairo-util.c). Not a title bar | A title bar = the client area starts further below the frame's top than it ends above its bottom; equal margins all round are a shadow | #94 |
| GNOME 50 Wayland, 1.93.1-264 AppImage: the borderless splash has a 36 px title bar (reported by players on OoliteProject/oolite#793); our #829 "6/6" pass did not catch it | The bundled libdecor-rs stores `libdecor_frame_set_visibility(false)` (SDL's borderless) but never reads it, so it always draws the title bar; upstream libdecor honours it (control build: splash unframed 3/3). Our checks only measured the game window; the splash was checked for position only, and on GNOME Wayland not at all | Stages: `observe.sh --splash` + `splash_titlebar`; framework: `splash_frame` + `test_splash_has_no_title_bar`. Summaries are PASS/FAIL per check with passed N/M. Lesson: a change that affects every window (decorations, focus) needs a check on every window | #94; coverage gaps #95-#99 |
| stages (#80): GNOME splash "off centre by dx=-1920 dy=-540" | GNOME lists a new window as 0x0 at (0,0) before it places it, and the first sighting was taken as the splash | `parse_observe` treats a window with no size as not there yet | #80 step 2a |
| stages (#80): `uitest run` on a kind stages environment: pytest INTERNALERROR, `FileNotFoundError: /tmp/out/<name>.parts/...` | pytest writes to `/tmp/out` in the container (as `player`, which cannot write to NTFS), and that folder did not exist; the host only creates `/out/<name>.parts` | The container script makes `/tmp/out/<name>.parts` first; root copies `/tmp/out` to `/out` every 2 s and at the end | #80 step 2a |
| kwin-xwayland: window 36 px lower after the F12 round trip | About KWin's title-bar height; within the 40 px tolerance | Not fixed, recorded | #11 (open) |
| mutter 2head: F12 did nothing (no focus) | Harness problem in both builds, not a game difference | Re-checked once the Debian image had `cvt` | #10 |
| Ubuntu 26.04 GNOME 50: game window has no title bar (upstream #793) | The AppImage does not bundle libdecor, so quick-sharun renames SDL3's `libdecor-0.so` reference to a library that does not exist. GNOME does not draw title bars for Wayland apps, and SDL3 uses native Wayland only when the compositor offers `fifo-v1` (GNOME 50 does, GNOME 46 does not). On 24.04 SDL3 runs through XWayland and GNOME draws the title bar, which hid the problem | Build: bundle libdecor-mini (`install_libdecor_fn.sh`, only with `OOLITE_DISPOSABLE_BUILD_MACHINE=true`), `DEPLOY_SDL=1`, quick-sharun pinned. Plain libdecor was not enough: it borrows the player's GTK plugin, so no title bar without it (3/3) and GTK3 loaded into the game with it. Workaround: `SDL_VIDEODRIVER=x11`. Verified on headless and headed GNOME 50 in an `ubuntu-desktop` container, Arch and Ubuntu builds, with and without the player's plugin. Our harness has no mutter-native window probe (#45), so this was measured by hand with `org.gnome.Shell.Eval`. Lesson: test a bundled library both with and without the matching host packages | #75 |
| Upstream AppImage build (#90): the log said `Installed libdecor-mini:` with no version | The libdecor-mini download installs as the pacman package `libdecor-rs` (0.1.2-1 on 2026-11-18), so `pacman -Q libdecor-mini` finds nothing. `get-debloated-pkgs.sh` takes it from the `continuous` release, the same one #81 downloaded | `install_libdecor_fn.sh` asks pacman which package owns `/usr/lib/libdecor-0.so.0`. Container build (`build_appimage_container.sh deployment`) checked on GNOME 50 stages, native and x11, 3 runs each: title bar every run (40 px native, 37 px x11), the same as the #81 CI build; with libdecor's GTK plugin installed, the game maps only the bundled `libdecor-0.so.0` and no GTK or GDK (`/proc/<pid>/maps`) | #90 |
| kwin X11 did not start | kglobalaccel crashed | Recorded in the run; later runs start | #36 |
| weston-native (#45): splash and game window "off centre" in every run, at a different place each time | weston's desktop-shell puts every new window at a random position (desktop-shell/shell.c `weston_view_set_initial_position`: `random() % range`), whatever the client asks for, and on native Wayland a client cannot position its own window (SDL ignores `SDL_WINDOWPOS_CENTERED` there). Oolite saves only its window size, never its position, so window position is not a supported feature on weston-native. Not a game bug, and not reported upstream for that reason | `random_placement = true` on weston-native: both centring tests are NOT APPLICABLE there, and the splash one maps to NA in the report | #45 |
| weston-native: splash title-bar check FAIL 0/3 with libdecor-rs 0.1.3 (upstream 1.93.1-266), though the screenshots show no title bar | libdecor-rs 0.1.3 hides a frame by unmapping its subsurfaces, not destroying them. weston's scene graph still lists them as `wl_subsurface` views of the game, each `[view is not mapped!]` at (0,0) -> (0,0) with no buffer, and the probe counted every subsurface as decoration | The weston probe leaves out subsurfaces marked unmapped, and any with no size | #126 |
| GNOME stages: keys and clicks NOT MEASURABLE (keys_na) | GNOME Shell offers clients no input-injection protocol, and XTEST from an X client never reaches Wayland clients | `uitest-shellinput` (stages/bin): GNOME Shell's Eval (the stages start it with `--unsafe-mode`) makes Clutter virtual devices, as GNOME Shell's own tests do. Checked in the Ubuntu 26.04 image (GNOME Shell 50.1): F12 press and release, pointer motion and a left click all reached the shell | #45 |
| mutter-native (GNOME Shell 51.2): the game had focus in run 1, not in runs 2 and 3; keys, clicks and F12 0/3 | The injected pointer crossed GNOME's top-left hot corner, which opened the overview (it takes focus) and held the pointer at x=0: a move to (300,200) landed at (0,200). Each launch on its own got focus 3/3 | `enable-hot-corners false` in the GNOME start stage; checked: the pointer lands where sent and the overview stays shut | #45 |
| mutter-native (GNOME Shell 51): clicks PRECONDITION `pointer_reaches_game` in most sessions; the crosshair stayed at the window centre and the game got no `wl_pointer` events | The actor under the pointer was a bare full-screen `Clutter.Actor`, opacity 0 and reactive: GNOME's startup `_coverPane` (`layout.js`), there "to block all events" until the startup animation completes. The start stage hid the overview as soon as the shell answered, which cut the animation short: `_startingUp` stayed true and the cover stayed up for good (266: 4 of 4 sessions, 264: 2 of 2; with the hide 0.5 s later, 3 of 3 cleared). No error in gnome-shell.log. The build plays no part: the hide happens before the game starts | The start stage waits (up to 60 s) for `Main.layoutManager._startingUp` to go false before hiding the overview; it takes about 4 s. Checked with 266: the pointer reached the game in 3 of 3 diagnostic sessions on Arch GNOME 51, and `title_menu_item_can_be_clicked` passed 3/3 on Arch GNOME 51 and 3/3 on Ubuntu GNOME 50 | #128 |
| GNOME stages: a new virtual pointer starts at the top left (0,0), on the hot corner | GNOME Shell 51.2 puts it there; seen in a trial with `global.get_pointer()` | `uitest-shellinput` moves its pointer to the middle of the screen as soon as it makes it, so the hot-corner setting is not the only guard | #45 |
| GNOME stages: keys test 0/3 native, 1/3 XWayland; the game logged the presses but the menu never moved | GNOME's key repeat was on, and GNOME repaints only about every 0.5 s in software rendering (measured with the stage's `after-paint`): one 0.6 s hold reached the game as 3 to 5 key-downs and the key-up in the same millisecond, so the game never saw the key held in a frame. The `key_repeat_off` precondition passed: it reads wayland-info, which the GNOME images lack, and "cannot read" counted as a pass | `gsettings set org.gnome.desktop.peripherals.keyboard repeat false` in the GNOME start stage (trial: one key-down per hold, holds of 0.6 s and 1.5 s arrive as separate down and up); `key_repeat_off` reads that setting for `keys = "shell"` and fails when it cannot read it | #45 |
| mutter-native: keys test still 0/3 after key repeat was off; the game logged 0 or 1 key presses | The new `uitest-shellinput` log (`UITEST_SHELLINPUT_LOG`, written beside the test logs) showed the framework sent one 0.1 s tap of Down and nothing more: one look at the screen under GNOME took longer than `press_until`'s 8 s `slow_cap`, so the taps never got longer, and at GNOME's 2 frames a second a 0.1 s tap is never seen. Focus was on the game for every command | `press_until` goes on doubling the tap up to `LONGEST_TAP` (1.3 s) whatever the time | #45 |
| wayland image: kwin and sway key, click and F12 tests failed, "uitest-fakeinput is not installed in this image" | The injectors' build step ran `pacman -S` on the package list cached in an earlier layer: Arch had replaced pkgconf, every mirror said 404. The step ended `...; rm -f ...`, so the failure still gave an image | `pacman -Syu` in that step, `&&` instead of `;`, and a `test -x` of both injectors; rebuilt: kwin-xwayland, kwin-native, sway-native PASS 3/3 on every test | #45 |
| arch image: every X11 window manager "failed to start" (`openbox: command not found`) after a change under `docker/` | The rebuild reused the cached first layer, whose package list was stale, and the window managers were installed with a plain `pacman -S`: every mirror said 404. The install loop printed `MISSING <package>` and carried on, so the image built with no window manager at all. The old image had worked only because it was built while the list was fresh | One `pacman -Syu` for the window managers that fails the build on any error, as in the wayland image; rebuilt: marco, xfwm4, openbox and muffin 1/1 on every test. `-Syu` also updates the image's other packages (muffin 6.6.3 became 6.8.6) | #98 |
| `uitest-shellinput`: the click never arrived; gnome-shell.log said "Unknown/invalid virtual device button 0x21b" | Clutter's `notify_button` takes button numbers (1 left, 2 middle, 3 right) and adds the evdev offset itself; BTN_LEFT (0x110) given as is became 0x21b | Map evdev BTN_LEFT/RIGHT/MIDDLE to 1/3/2 first; any other code is an error that says which ones work | #45 |

## The game and how it reads input

- **The game reads keys and the mouse once per frame.** A tap shorter than a frame is lost (down and up in the same frame). The
  harness holds a key only until the screenshot shows the change, and where a look is slow it taps, doubling the tap when the game
  ignored it and remembering the tap that worked (#26, #39, #42).
- **A held key moves a menu once per frame**, so fixed holds (1 s, 1.5 s) moved 0 rows or several depending on the frame rate. Selecting
  by clicking the row is steadier where the mouse works (#26, #28).
- **The first mouse motion after the game warps the pointer is ignored**, so a click moves twice (x+1, then x) and settles first (#28).
- **The game draws its crosshair where it thinks the pointer is,** starting at the window centre. Before each click the harness looks
  whether the crosshair has left the centre; if the click then does not work, it fails as PRECONDITION pointer_reaches_game (until
  #128 the harness stopped there, before clicking: see "Judge a test by its outcome" below). On headless GNOME 51 the pointer
  missed the game for whole sessions, and because it hit 266 more often than 264 it first looked like a libdecor-rs 0.1.3 regression: a
  0/3 against 3/3 comparison of separate runs, and a bisection whose control also failed. The cause was GNOME's startup cover (see the
  environments table), a race that happens before the game starts, so the build never mattered. Rerun the unchanged control alternately
  with the candidate before blaming a build (#128).
- **The game's log is evidence that input arrived, never the verdict.** In #773 the game logged nothing wrong while it had no title
  bar and no focus. Wait on what the window manager and the screenshot show; read the log to explain a failure ("the game logged 0 key
  presses") or to decide whether to send a fallback F12. The log is written about every 2 s (#42, `game_log.py`).
- **F12 is judged by full-screen state**, not size: X11 `_NET_WM_STATE`, KWin `fullScreen`, sway `fullscreen_mode` (#42).
- **The saved window size** is restored by #774 (upstream #775); the test reads both the window and the size the game asked for (#36).

## Screens and OCR

- The old render and keys tests passed on broken builds. They were replaced by screen-verified title-menu tests (OCR on the window),
  with a negative control proving they fail on a broken build (#6, #9, #20).
- OCR crops are padded (a share of the row height, capped at half the gap to the next row), because tight crops lost letters (#42).
- Menu rows are split where lines switch between the highlight bar and text; "Exit Game" used to merge with the row above (#42).
- A settled highlight is read by waiting for it to stop moving, not with a fixed sleep (#7).

## Harness and runner

- **Run the framework tests with `docker/run-framework-tests.sh`**, which mounts the whole repository read-only. Mounting only this
  folder gave 18 errors, `FileNotFoundError: '/tests/ui/app/test_launch.py'`, because `test_plugin.py` reads the game's tests in
  `<repo>/tests/ui`. On the host the OCR tests skip without tesseract, so a host run is not a full result (262 passed in Docker, none
  skipped, 2026-11-08; #80).
- **Scripts need the executable bit in git, not just on disk.** The stage scripts were committed from the NTFS checkout, where every file shows as executable and `core.fileMode=false`, so git stored them as `100644` and nobody noticed. On an ext4 checkout `uitest stages run` failed at once with `PermissionError` on `stages/resolve.sh`. Set the mode with `git update-index --chmod=+x FILE` (it works whatever `core.fileMode` says); `tests/test_script_modes.py` fails, naming the file, when a file that starts with `#!` is not executable (#91). Outside the framework that test does not look: `ShellScripts/Linux/build_appimage_container.sh` was committed `100644` too, which would have broken the README command; `git ls-tree` shows the mode (#90). The disk check could still pass while git recorded `100644` (splash_pick.py in #94: executable on disk, `core.fileMode=false`), so CI now also reads git's own modes, `python3 -m oolite_ui_test_framework.git_modes` in the clang-format job, and the main checkout (ext4 now) has `core.fileMode=true`, after its files' disk modes were set to what git records (they were all 755, copied from NTFS) (#100).
- **Two ways to authenticate curl add up.** The CI build of the AppImage failed with a 401 from GitHub in `get-debloated-pkgs.sh` (run 44275837484), although the same build had passed in a local container. `~/.curlrc` already set an `Authorization` header and `GITHUB_TOKEN` made the script add a second one. We first dropped `GITHUB_TOKEN` there; upstream #827 then removed `~/.curlrc`, so the token is sent once and the variable is right again. A local run without a token cannot show this: check it with a dummy token and a `curl` shim that counts `Authorization` headers and strips them before the real call, so no real token is put in a test container. CI then proves the real token (run 45496710187) (#90).
- **Slow package mirrors stall test containers.** In `ubuntu:26.04` containers the default `archive.ubuntu.com` stopped for more than 20 minutes on a single 12.9 MB download, twice (2026-11-18, #90). Point the throwaway container's apt sources at a mirror near where the machine is (e.g. `au.archive.ubuntu.com`), and put a time limit on container test runs so a stall shows as a failure, not a hang.
- **Preconditions fail with their own reason**, `PRECONDITION <name>: <expected, found>`, instead of a misleading assertion. Each one in
  `preconditions.py` says how it was learnt (#32).
- **Results are written as each run finishes**, and copied into `<name>.raw` every 2 s, so a long run shows progress and a stopped run
  keeps what it measured (#52).
- **`docker run --init`**: the container's PID 1 was a shell, which ignores signals it has no handler for, so stopping uitest left the
  container running. With `--init`, stopping uitest stops the container (#47 work).
- **Container output is chowned back** to the host user; the containers still run as root because the window managers and dbus expect
  it (#12, #19).
- **One shared game launch per run** for the read-only tests; pytest 7 relaunched it before every test until the same `Case` objects
  were reused. Tests that change state get a private launch, and shared-launch tests run first (#7, #25).
- **Wait for readiness, not fixed sleeps**: about half the time per matrix (#7, #25).
- **Host mode** runs every test with pytest from its own venv; the helper container serves one long-lived `xtool serve` because a
  `docker exec` per call (0.2 s) was too slow for hold-and-look (#15, #35).
- **The wayland image once failed to build** (wrong `COPY` path), and every Wayland environment was then skipped as "not available".
  The `input_tool` precondition now catches a missing tool (#29).
- **Images rebuild when their sources change.** uitest built an image only when it was missing, so a new injector in `docker/` never
  reached an existing image (sway-native failed every input test with `PRECONDITION input_tool`). Images are labelled with a hash of
  their Dockerfile and `docker/`, and rebuilt on a mismatch (#44).
- **A partial run says so**: `--tests` adds "PARTIAL RUN" to the purpose so it is never read as a full pass.
- **Long runs are unattended, so nothing may stop them part-way.** One `uitest` call for the whole matrix lost every later cell to
  a hung container (no timeout) or a crash. `--cell-timeout` stops a cell (`docker kill` on a named container) and records a HARD line;
  `run_unattended.sh` runs each build x environment x screen as its own `uitest run`, resumes, and keeps the machine awake. Docker
  names allow only `[A-Za-z0-9_.-]`, so the container name is not `safe_name()` (which keeps `+`) (#61).
- **The `uitest` driver must import with the standard library only.** CI runs it with the runner's plain python3. `preconditions.py` imported pytest at the top, so every CI job failed with `No module named 'pytest'`;
  locally pytest was installed and it never showed. pytest is now imported inside `require()`, and `test_driver_imports_without_pytest_or_pillow` imports `hostrun`
  with pytest and Pillow blocked. The job had never run before: `workflow_run` listed only `master`, and this fork builds on
  `stickleprojects` (#78).
- **An environment that never ran is not a pass.** On 2026-12-07 (#45) gnome-wayland-native hit a hard failure before any test (copying the AppImage's folder: `Permission denied`). It counted as neither a pass nor a fail, so the summary said "fails on: nothing", "Result: 3 passed" and PASS. A HARD line now puts the environment under "NOT TESTED (never ran ...)" in the summary, adds "N environment(s) not tested" to `Result:`, and makes the run FAIL (#105).
- **A green build run may have built nothing.** Since #116, a build run whose change touched only `.claude/`, Markdown or this framework skips the platform builds, still ends "success", and uploads no AppImage. CI's `ui-tests` job used to download the AppImage from the run that triggered it, so it would have failed on those runs. It now falls back to the newest unexpired AppImage built on the same branch: the game is unchanged, so that AppImage is the one to test. A run ID given by hand is never swapped.

- **A new compositor is one module (#111).** Adding a native Wayland compositor used to touch five shared places (the probe file,
  `make_probe`, `PROBES` and `WINDOW_PROBES`, `Session.start`, `fakeinput.BINARIES`) plus name checks in `session.py`; two people
  adding two compositors would have conflicted. Each compositor is now `probes/<name>.py` with a `PLUGIN`, found by itself. Two
  tests keep it that way: `test_plan.py` pins which probes, backend, hooks and injector every environment gets (recorded before the
  move, unchanged after), and `test_probe_plugins.py` fails if shared code chooses by a compositor's name. The old backend chain
  (sway's backend subclassing KWin's, weston's subclassing sway's) became one `CaptureBackend`, so no module imports another.
- **Adding a desktop edits no shared code (#121).** After #111 three shared places still had to change for a new desktop: the
  report's display names (`FAMILY_NAMES` in `matrix.py`; a family not listed showed capitalised, "Icewm"), host mode's desktop list
  in `envinfo.py`, and the injector builds in `Dockerfile.wayland`. Each family is now a `[families.<name>]` table in
  `environments.toml` (name, host-mode `detect` names, `version_cmd`, inherited by its environments), and each injector a folder
  `docker/injectors/<keys mode>/` with a `build.sh` the Dockerfile runs. `test_probe_plugins.py` fails if `matrix.py`, `envinfo.py`
  or `report.py` names a family, if `Dockerfile.wayland` names an injector, or if a plugin's injector has no folder. Proof that
  nothing moved: run 4's report re-rendered the same apart from its title (the file name), and all 23 environments keep their version command.
  Found on the way: the report's "cross-checked with KWin D-Bus" line read a raw field (`xcheck`) nothing has written since #3; removed.
- **`uitest compare` judged only the RESULT-line criteria**, so a check that exists only as TEST lines could go from 3/3 to 0/3 with
  no verdict and the comparison still ended PASS: click on mutter-native, 3/3 in run 4 and 0/3 in both libdecor-rs 0.1.3 candidates,
  gave "0 REGRESSED". A run of only TEST-only checks (`--tests title_menu_item_can_be_clicked`) also said "nothing was measured", exit
  2, though every run passed. Now every matrix column without a RESULT criterion is judged from its TEST lines (SUSPECT on 3 runs,
  REGRESSED with enough), a run's TEST lines count in its pass or fail, a SUSPECT cell ends the comparison NOT PROVEN instead of
  PASS, and each build's matrix is labelled control or candidate and shows only what that build ran. The same reproduction now
  reports click on mutter-native as SUSPECT for both candidates (#124).
- **Every desktop has an observe stage that sees what the tests see.** Before #80 step 2c only GNOME had `observe.sh`; on kwin,
  sway, weston and the X11 window managers, checking a window by hand meant a throwaway script, whose view could differ from the
  probes'. Each one's `observe.sh` is now two probe lists passed to `python -m oolite_ui_test_framework.probes observe`, which merges
  them as the tests do and prints null for a field no probe measured (the old command printed false or 0, which read as a
  measurement). Two checks keep the scripts honest: offline, every environment's script must name its `probes`; live, the
  precondition `observe_stage_agrees` runs the script beside the tests' probes. Screenshots stay refused on weston: a second VNC
  client would stop it (#53, #80).
- **CI reads the desktops from environments.toml, and checks every input before it runs.** The old workflow listed its 12
  desktops by hand, tested only the AppImage just built, and ran by itself after every build, which cost build minutes, so it was
  turned off (2026-12-07). Its last run had failed on one test (sway-xwayland keys, 1 run) while its report said "4 passed" (#124).
  Now `uitest ci-plan` turns a selection into one job per Docker image, `uitest fetch` takes any build (run, release, URL), and
  `uitest merge` joins the jobs' result sets into one desktop matrix. A test of the merge compares the whole matrix section with
  one run's: its first version compared the section's heading only, and passed for that reason (#108).
- **A workflow matrix from JSON holds `include` and lists, nothing else.** The first CI trial (run 48356663003, 2026-12-10)
  planned its jobs, then never started one: `ci-plan` also printed `"skipped": {name: reason}`, GitHub read that key as a matrix
  variable, and a variable must be a list ("Error when evaluating 'strategy' ... A mapping was not expected"). The error was shown
  only on the run's web page; the jobs API and the annotations did not list the job at all, and `summary` failed with "no job
  kept a result set". The left-out environments now go to stderr only, and a test checks the printed JSON is a matrix GitHub
  accepts. shellcheck and a YAML parse cannot see this: the matrix exists only at run time (#108).
- **Whatever makes a probe closes it, on every way out.** A kwin probe starts `dbus-monitor` (and loads a watcher script into
  KWin) as soon as it is made. `probes observe` (#80) and a plugin test never closed theirs: each kwin `observe.sh` call left both
  running for the rest of the session, and each host run of the test left a `dbus-monitor` on the desktop's session bus, orphaned to
  systemd. Six were found from three old worktrees, one of which `tidy-worktrees` could not remove because of them. `probes
  observe` now closes its probes in a `finally`, and those made before a later spec fails; the real-probe test runs its own
  `dbus-daemon`, so it neither touches the desktop's bus nor passes because `dbus-monitor` had no bus to stay up on (#134).
- **Is it ours or a library's? Use the guide and its scripts,** [docs/investigating.md](docs/investigating.md) and `investigate/`.
  On 2026-12-09 the libdecor-rs 0.1.3 check was done by hand: `gh run download` refused the CI artifact with a false "path
  traversal", the control AppImage (one library swapped) was built with a dozen commands, and the weston diagnostic was a throwaway
  script. Two of its three findings were wrong at first: a probe bug (#126) and a GNOME startup race (#128) both looked like
  libdecor-rs bugs. The scripts make each step one command (`swap-lib.sh` rebuilt that control identical to the hand-built one), and
  the guide puts the two lessons first: a same-day baseline run alternately with the candidate, and a look inside the desktop
  (`weston-scene.sh`) before trusting a probe (#123).

## Coverage write-ups

- [docs/coverage.md](docs/coverage.md): **what the tests cover**, the desktop matrix of what was tested where (generated with
  `uitest coverage RAW...`), the windows, builds and OSes, and the issue for each gap. Update it in the same PR as any coverage change (#99).
- **Name the windows a pass covers.** The #829 result "6/6, titlebar 40/37" was for the game window only, and the splash bug shipped
  (#94). Reports now list "Windows measured" and the `Scope:` line says "on the splash and the game window" (#99).
- **Write every count one way: runs passed / runs, then the verdict.** "FAIL 0/3" was read as "failed 0 times" when it meant
  "passed 0 times", because some outputs counted failures and others passes. Every pass count now reads `3/3 (PASS)` or `0/3 (FAIL)`;
  a failure count, where a comparison needs one, is said in words ("failed in 3 of 5 runs"). The desktop matrix replaces the
  "Failure counts per cell" table (#102).
- **A hand-kept list of columns drifts; let the tests say where they belong.** The first desktop matrix mapped each column to its
  tests, and to a window, in a fixed list: a new test never showed until someone edited it, nothing checked the window label against
  what the test measured, and "F12" combined two tests, so `2/3 ❌` did not say which failed. Now each test names its column and
  windows with a `ui` marker (closest wins: function, class, module, folder), every `pass_fail` check declares the window it reads and
  `enforce()` fails a test that measures a window it does not declare, and the TEST lines carry `column=` and `window=`, so the report
  builds its columns from the data. F12 is two columns, and a failing column with several tests gets a note naming the test. Raw files
  from before keep rendering through `matrix.LEGACY` (#109).
- [docs/weston.md](docs/weston.md): what is tested on weston and how: the VNC backend's seat for keys, clicks, focus and screenshots,
  and the dead ends on the way (#53).
- **A report is read where we never see it, so it must not print what does not apply.** A one-build report printed the three
  comparison sections empty ("Exit code 1 only if a candidate () is REGRESSED"), the footer sat mid-report, a 19-row decorations table
  said the same thing on every row, and "(#98)" pointed upstream readers at OoliteProject's #98. Now: comparison sections only with two
  builds, the footer last, a same-everywhere table as one sentence, and fork issues as `stickleprojects/oolite#N` links outside the
  Purpose (#112). Two older count bugs went with them: `--report-only` assumed a build called `base` and said "0 passed" (#69), and
  sets joined by cell listed one Builds row per cell (#66).
- **A report that is one half of a comparison must say so.** The control's own report (`results/<name>-<label>.md`) showed 264's
  GNOME Wayland failures with nothing to say they were the expected baseline, and was read as new failures. It also labelled every
  build "(control)", the candidate included, because a single-build report treated its one build as the control. Each build's report
  now opens with its side and a link to the comparison; a build run alone has no role (#112).
- **A cold reader needs three answers on the first screen: what is broken, did anything regress, was it really tested.** The report
  opened with an internal run name, a headline built from the RESULT criteria only (so F12 and click failures were missing) and a long
  scope disclaimer before the matrix. It now opens with a title naming the builds and desktops, a Summary built from the desktop matrix
  (every failed check, TEST-only ones included, as known bug / failed / flaky with its issue), and a regression line that says plainly
  when none can be stated (one build). A verdict table's worst outcome no longer hides a fix on the same desktop (Weston, 10 Dec:
  STILL BROKEN on renders, fixed splash and F12 big). Evidence (command line, files, re-render line) follows the matrix; the long
  sections are folded (#112).
- **A verdict must read every result of a check, not just the criteria that happen to cover its column.** The F12 column was
  judged only from t_frame / t_focus / t_centred, which measure the window after the toggle and pass even when it stays full screen,
  so the F12 test's own failures were skipped: the 10 Dec report said F12 WORKS on GNOME, Mutter and Weston native Wayland while the
  matrix showed rel264 0/10 and up266 10/10. A column's TEST lines are now judged too, and the worse outcome or the change (FIXED
  over WORKS) wins. Centring is the exception: the report re-judges it from the recorded geometry with --tol (#151).
- **One name for one thing.** The report named a desktop three ways (`GNOME 50.1 | Wayland`, `gnome-wayland-native`, `gnome 50.1
  (Wayland native, Ubuntu 26.04)`) and a check two ways (`splash_bare`, `splash no title bar`), so a reader could not tell they were
  the same. Every section now says `Ubuntu 26.04 · GNOME 50.1 · Wayland` and the matrix's check names, in the matrix's row order;
  the environment ids stay only in the command line that repeats the run (#112).
- **Record where a build came from when the run starts; it cannot be recovered later.** The raw files kept the AppImage's file name,
  sha256 and local path, which tell a reader upstream nothing about which release or CI run it was. `uitest fetch` knows, so it writes
  `<AppImage>.source.json`; the run records it (or `--source`, or "a local file", never its path, which shows the tester's folders) in its SET and BUILD lines, and Evidence links it.
  Raw files from before say "not recorded" rather than guess from the path (#112).
- Every report has a **"What cannot be tested where"** table, built from the run's own skip reasons: a limit that is fixed drops off
  by itself.

## Rules of thumb

- **Never mount `/tmp/.X11-unix`**; mount only the X0 socket file. A compositor container once replaced the host's socket.
- **Compare against stock.** Several "regressions" were the environment or an existing game bug (the sway clicks, the weston (0,0)).
  Run the stock build under the same probe before blaming a PR.
- **Look at timing when failures cluster.** The weston (0,0) looked random until the run start times showed a 5-minute cliff.
- **Test where players are, not only where we build.** Players run the release AppImage on any distro. `openbox-fedora` and
  `openbox-ubuntu` (#74) run it on Fedora's `/usr/lib64` and Ubuntu's multiarch layouts, and CI tests every AppImage it builds (#73).
- **A pass is only what was tested.** "PASS" or "2 passed" is a statement about the tests and environments listed under
  *What a pass covers* in the report (and on the `Scope:` line), never "the build works". Say what passed, and where, when quoting a result.
  Lesson of upstream #777/#778: a green CI step was reported as a working fix and the AppImage it built did not work (#67, #68).
- **Say "no regressions" when there are none.** A capitalised `0 candidate cell(s) REGRESSED` in a morning summary read as an alarm, and it
  took a while to see the count was zero. The report and its FINAL line now say "no regressions" and keep the capitalised verdict for real regressions (#108).
- **GitHub's hosted runners have no `udmabuf`.** They are Azure VMs whose base kernel modules leave it out, so KWin had no render device and
  the whole Wayland job stopped at `modprobe`. The workflow now installs `linux-modules-extra-$(uname -r)` when `modprobe` fails, and if the
  device still is not there it warns and carries on, so KWin fails its `render_device` precondition by name and the other desktops run (#108).
- **Test the desktops that differ, not every desktop, by default.** For an SDL game the X11 window managers behave alike (every one passed
  every run), while Wayland compositors differ in who draws the title bar, which is where the libdecor bugs were. The CI default, `standard`,
  keeps one X11 desktop, the players' distributions (packaging), GNOME XWayland and every native Wayland compositor; `all` keeps the rest (#108).
- **A report shows what was asked for.** Every desktop the run did not select showed as a row of NOT TESTED ("kwin ? (XWayland)"),
  which read as a gap. Such desktops are now named once, "Not in this run (not asked for)"; NOT TESTED is kept for a desktop that was
  asked for and never ran. The FINAL line counts each desktop once, by its overall result, so its numbers match the headline (#138).
- **Give the slow, heavy desktops their own pipeline.** The GNOME images are about 5 GB each and GNOME takes about 6 minutes a run,
  so running them in the main pipeline would double its time and overfill GitHub's 10 GB cache. `ui-tests-gnome.yaml` runs them one job
  per desktop, and `uitest ci-plan --gnome` plans it from the same `environments.toml` (#140).
- **Follow the pointer hop by hop, without screenshots.** A click whose pointer never reached the game (#128) can be lost in
  GNOME Shell, in XWayland or in the game. uitest-shellinput logs where GNOME Shell put the pointer and the actor and window
  under it; each click logs where the X server has it (`pointer-<env>.log`, xpointer.py), and a failed `pointer_reaches_game`
  adds that too. Only the last hop, the game, needs its crosshair on screen.
- **Listen for what the game is sent.** X lets any client select pointer motion on any window, so the tests can see the motion events
  the X server sends the game's window without touching the game (`xpointer.Watch`). In the run that reproduced #128, GNOME Shell and
  XWayland both had the pointer over the game and the game's crosshair did not move; the listener says whether the game was sent the motion.
- **Listen in the kind of event the game gets, and only that.** The X server delivers a pointer event to a window in one kind only, to
  every client that asked for it: X Input 2 (XI2) if any client asked for XI2 there, else core. Oolite's SDL3 asks for XI2, so a
  core-only listener heard 0 motion events in all 10 runs of CI run 48471671146, 8 of which passed. Asking for XI2 instead takes the core
  events away from a game that uses them (on Xvfb, a core game got 3 motion events alone and 0 with an XI2 listener on), which would
  break the click being watched. So the listener asks for XI2 only when the game's process has loaded SDL3 (`/proc/<pid>/maps`, the pid
  from the window's `_NET_WM_PID`), and says why when it does not. That trusts SDL3 to use XI2; it falls back to core events only where
  XI2 cannot be set up (not on XWayland), and no client can ask the X server what another client selected.
- **Follow every hop, and use the events that cannot take anything away.** Raw motion (XI2 `RawMotion` on the root) is a stream of
  its own: it shows the X server got the device motion, even while another client grabs the pointer, and takes no event from anyone.
  On Xvfb, under another client's grab: 3 raw motion events, 0 to the game's window, 0 to the game. Announce XI 2.2: a 2.0 client gets
  each slave device's raw event as well as the master's (6 for 3 moves). Warps (`xdotool mousemove`) make no raw motion; XTest and
  XWayland's devices do. For the last hop, SDL3 logs every event it hands the game with `SDL_EVENT_LOGGING=2` (to stderr, the game's
  `out.log`; no game change), so the pointer log says whether SDL got the motion and where.
- **Wait on events, not on a clock, for something short-lived.** The game shows its splash only while it loads, then replaces it:
  1.8 s on a cold start, about 0.9 s from the second launch on (the game log's "Loading complete in"). A sampler that looks every
  half second missed it in 5 of 10 runs (#143). The X server tells any client that asks (SubstructureNotify on the root) about each
  top-level window as it is created, with its size, and each one a window manager reparents into a frame on map; so in the GNOME
  stages cells the startup sampler waits on those events and looks the moment a game window maps (`xwindows.MapWatch`,
  `UITEST_X_EVENTS`), and records each game window it mapped (`startup_x_windows`). Native Wayland games make no X windows: there the
  sampler keeps its fixed interval.
- **A test that leaves state behind can make the next run's test prove nothing.** All runs of a GNOME cell share one desktop session,
  so from run 2 the pointer was already on the click target, left there by the run before: in CI run 48480584407 SDL in the game got
  no mouse motion in runs 2-10, and the click still passed. Each click now starts its pointer at the window centre, inside the window so
  no window manager moves the focus. The hop-by-hop log is what showed it; a pass alone never would have.
- **Judge a test by its outcome; let the checks on the way only explain a failure.** The click test stopped before clicking when the
  game's crosshair had not left the window centre. When the pointer was already on the target (left there by the run before, see
  above), the game sometimes got no motion and drew no crosshair for it, so the test failed without ever pressing the button, though
  the click would most likely have worked (#128: 1 in 10 runs). Now the click is always made and judged by the menu row it selects; the
  crosshair and the pointer's hops are only added to the reason when the click does not work.
- **A NOT MEASURABLE should say what was seen.** The splash check is NOT MEASURABLE when the startup sampler sees no size change; it now
  lists each window size it saw and when (`startup_sizes`), so the report shows whether the splash was missed or never appeared (#143).
- **Software rendering hides timing**: every headless environment uses llvmpipe; frame times are not what users see (#48).

## Still open

- **Coverage gaps**, tracked as issues: F12 on native Wayland (#43: done for kwin- and sway-native), screenshots on mutter/weston native (#44: done for sway- and weston-native), window observation on
  mutter/weston native (#45; weston focus and full screen: #53), splash on native Wayland (#46: done for kwin-native; mutter and weston wait on #45), software rendering only, and headed sway does not start (#48), nothing
  past the title menu (#49), precondition reasons inside a test (#50). A full re-baseline is #14; real desktops #13.
- **F12 on native GNOME is libdecor-rs, not Oolite (#45)**: with 1.93.1-264 the first F12 goes full screen; on the second the game asks for a 1280x720 window and gets 1912x1040 (1920x1080 less a libdecor frame), and mutter keeps the window full screen. The same AppImage with only `lib/libdecor-0.so.0` swapped for the C libdecor 0.2.5 (from the PR #81 AppImage, repacked) passed F12, the splash check, the game window's title bar and keys 3/3 on both mutter-native and gnome-wayland-native (results uitest-20261207-232353-swap, uitest-20261207-233543-swap). Not fixed here: the C libdecor needs the host's libdecor plugins (none: no title bar; with them it can load GTK), which is why the AppImages bundle libdecor-rs. The fix belongs in libdecor-rs (alongside libdecor-rs#7, the splash frame), or is a build choice for the maintainers.
- **#27**: on kwin, openbox and xfwm4 the game sometimes ignored or delayed a key press it had received (closed; reopen if it returns).
