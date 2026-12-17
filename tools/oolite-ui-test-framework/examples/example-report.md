<!-- EXAMPLE – real results. The report of the 1.93.1-264 release AppImage (sha256 c423f330c2e1) on every Docker desktop, 3 runs each,
     from the overnight run of 9 Dec 2026 (results/overnight-20261209/rel264-vs-up266-rel264.raw), rendered by the current report code
     with --report-only. The raw file, logs and screenshots are in that result set, not in this folder. -->

# UI test report: `rel264` on 19 desktops

Run started 2026-12-09 23:00, 3 runs per desktop, at 1920x1080, framework uitest 1.77.1a-3290-gc5c4f622b-dirty.

## Purpose

Overnight 2026-12-09: the 1.93.1-264 release (libdecor-rs 0.1.2) against upstream 1.93.1-266 (libdecor-rs 0.1.3), every Docker desktop, 3 runs, every test with F12, at 1920x1080, with the fixed GNOME start (#128). The reference matrix for the #108 CI trial.

## Summary

**`rel264`:** 15 of 19 desktops pass every check.

| | Check that failed | Where | Runs passed | Issue |
|---|---|---|---|---|
| ❌ known bug | splash no title bar (the splash has no title bar) | Arch · Mutter 51.2 · Wayland; Arch · Weston 15.0.1 · Wayland; Ubuntu 26.04 · GNOME 50.1 · Wayland; Ubuntu 26.04, no libdecor plugins · GNOME 50.1 · Wayland | 0/3 each | [OoliteProject/oolite#793](https://github.com/OoliteProject/oolite/issues/793) |
| ❌ known bug | game window F12 (full screen and back) | Arch · Mutter 51.2 · Wayland; Arch · Weston 15.0.1 · Wayland; Ubuntu 26.04 · GNOME 50.1 · Wayland; Ubuntu 26.04, no libdecor plugins · GNOME 50.1 · Wayland | 0/3 each | [OoliteProject/oolite#793](https://github.com/OoliteProject/oolite/issues/793) |
| ❌ known bug | game window F12 big (F12 with a saved window larger than the screen) | Arch · Mutter 51.2 · Wayland; Arch · Weston 15.0.1 · Wayland; Ubuntu 26.04 · GNOME 50.1 · Wayland; Ubuntu 26.04, no libdecor plugins · GNOME 50.1 · Wayland | 0/3 each | [OoliteProject/oolite#793](https://github.com/OoliteProject/oolite/issues/793) |

**Regressions:** none can be stated. This run tested one build, so there is no baseline to compare with. To compare, run again with two `label:AppImage` arguments: the first is the control, the build the others are measured against.

**Scope:** 22 test(s) on the splash and the game window in 19 environment(s) (containers, software rendering); not covered: gameplay, HTTPS, sound, GPU, real desktops (see *What a pass covers* below)

## What failed

| Desktop | splash no title bar | game window F12 | game window F12 big |
|---|:-:|:-:|:-:|
| Arch · Mutter 51.2 · Wayland | 0/3 ❌ | 0/3 ❌ | 0/3 ❌ |
| Arch · Weston 15.0.1 · Wayland | 0/3 ❌ | 0/3 ❌ | 0/3 ❌ |
| Ubuntu 26.04 · GNOME 50.1 · Wayland | 0/3 ❌ | 0/3 ❌ | 0/3 ❌ |
| Ubuntu 26.04, no libdecor plugins · GNOME 50.1 · Wayland | 0/3 ❌ | 0/3 ❌ | 0/3 ❌ |

**Passed every check (15):** Arch · KWin 6.8.4 · XWayland; Arch · KWin 6.8.4 · Wayland; Arch · Marco 1.29.0 · X11; Arch · Muffin 6.8.6 · X11; Arch · Mutter 51.2 · XWayland; Arch · Openbox 3.6.1 · X11; Arch · Sway 1.12 · XWayland; Arch · Sway 1.12 · Wayland; Arch · Weston 15.0.1 · XWayland; Arch · Xfwm4 4.20.0 · X11; Debian 12 · KWin 5.27.5 · X11; Debian 12 · Mutter 43.8 · X11; Fedora 44 · Openbox 3.6.1 · X11; Ubuntu 26.04 · GNOME 50.1 · XWayland; Ubuntu 26.04 · Openbox 3.6.1 · X11.

## Desktop matrix

| Key | |
|---|---|
| ✅ every run passed | ❌ at least one run failed |
| ➖ not applicable (not a feature there) | ❓ not measurable (a gap in the test tools) |
| not run: the environment or the test did not run | `3/3` = runs passed / runs measured |
| ¹ ² … = see the notes under the table |  |

| OS | Window manager | Session | start |  |  | splash |  | game window |  |  |  |  |  |  |  |
|---|---|---|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|
| | | | **prereqs** | **launch** | **renders** | **no title bar** | **centred** | **title bar** | **centred** | **focus** | **size** | **keys** | **click** | **F12** | **F12 big** |
| Arch | KWin 6.8.4 | XWayland | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ |
| Arch | KWin 6.8.4 | Wayland | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ |
| Arch | Marco 1.29.0 | X11 | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ |
| Arch | Muffin 6.8.6 | X11 | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ |
| Arch | Mutter 51.2 | XWayland | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ |
| Arch | Mutter 51.2 | Wayland | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 0/3 ❌ ¹ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 0/3 ❌ ² | 0/3 ❌ ² |
| Arch | Openbox 3.6.1 | X11 | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ |
| Arch | Sway 1.12 | XWayland | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ |
| Arch | Sway 1.12 | Wayland | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ |
| Arch | Weston 15.0.1 | XWayland | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ |
| Arch | Weston 15.0.1 | Wayland | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 0/3 ❌ ³ | ➖ ⁴ | 3/3 ✅ | ➖ ⁴ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 0/3 ❌ ⁵ | 0/3 ❌ ⁵ |
| Arch | Xfwm4 4.20.0 | X11 | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ |
| Debian 12 | KWin 5.27.5 | X11 | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ |
| Debian 12 | Mutter 43.8 | X11 | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ |
| Fedora 44 | Openbox 3.6.1 | X11 | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ |
| Ubuntu 26.04 | GNOME 50.1 | XWayland | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ |
| Ubuntu 26.04 | GNOME 50.1 | Wayland | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 0/3 ❌ ¹ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 0/3 ❌ ² | 0/3 ❌ ² |
| Ubuntu 26.04 | Openbox 3.6.1 | X11 | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ |
| Ubuntu 26.04, no libdecor plugins | GNOME 50.1 | Wayland | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 0/3 ❌ ¹ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 0/3 ❌ ² | 0/3 ❌ ² |

**Notes**

¹ Splash has a title bar on GNOME Wayland: the bundled libdecor-rs ignores the request to hide the splash window's frame. Proven: with libdecor-rs replaced by the C libdecor 0.2.5 it passes 3/3, but that build loaded the host's own decoration plugin, so it is not yet a fix the AppImage can ship ([stickleprojects/oolite#98](https://github.com/stickleprojects/oolite/issues/98)). Workaround: SDL_VIDEODRIVER=x11 (the XWayland row). ([OoliteProject/oolite#793](https://github.com/OoliteProject/oolite/issues/793))  
² F12 does not return to a window on GNOME Wayland: on the second F12 mutter keeps the window full screen. The cause is libdecor-rs, proven the same way (3/3 with the C libdecor and the host's decoration plugin). Workaround: SDL_VIDEODRIVER=x11. ([OoliteProject/oolite#793](https://github.com/OoliteProject/oolite/issues/793))  
³ Splash has a title bar on Weston Wayland, as on GNOME Wayland. It passes with the C libdecor and the host's decoration plugin ([stickleprojects/oolite#98](https://github.com/stickleprojects/oolite/issues/98)). ([OoliteProject/oolite#793](https://github.com/OoliteProject/oolite/issues/793))  
⁴ Weston places each new native Wayland window at random and the game cannot choose its position, so centring is not a feature there (see docs/weston.md).  
⁵ F12 does not return to a window on Weston Wayland, as on GNOME Wayland. It passes 3/3 with the C libdecor and the host's decoration plugin ([stickleprojects/oolite#98](https://github.com/stickleprojects/oolite/issues/98)). ([OoliteProject/oolite#793](https://github.com/OoliteProject/oolite/issues/793))  

| Column | What it checks |
|---|---|
| prereqs | the test tools work in this environment |
| launch | the AppImage runs and the game starts |
| renders | the game draws its title screen |
| splash no title bar | the splash has no title bar |
| splash centred | the splash is centred |
| game window title bar | the game window has a title bar |
| game window centred | the game window is centred |
| game window focus | the game window gets keyboard focus |
| game window size | the saved window size is restored |
| game window keys | the title menu responds to keys |
| game window click | a title menu item can be clicked |
| game window F12 | full screen and back |
| game window F12 big | F12 with a saved window larger than the screen |

## Evidence

**Builds:**

| label | AppImage | sha256 (short) | source | note |
|---|---|---|---|---|
| rel264 | Oolite-1.93.1-264-deployment-x86_64.AppImage | c423f330c2e1 | not recorded |  |

- `rel264`: started 2026-12-09 23:00, AppImage built 2026-12-07 14:38, framework uitest 1.77.1a-3290-gc5c4f622b-dirty

To run it again, in tools/oolite-ui-test-framework with the AppImage(s) at hand:

```
./uitest.py rel264:Oolite-1.93.1-264-deployment-x86_64.AppImage --env marco,xfwm4,openbox,openbox-fedora,openbox-ubuntu,muffin,kwin,mutter,kwin-xwayland,kwin-native,sway-xwayland,sway-native,mutter-xwayland,mutter-native,weston-xwayland,weston-native,gnome-wayland-native,gnome-wayland-native-noplugins,gnome-wayland-x11 --screens 1920x1080 --runs 3 --toggle --desc "what the run is for"
```

To render this report again from its raw file, with no reruns: `./uitest.py --report-only rel264-vs-up266-rel264.raw`

**Files next to this report:**

- [`rel264-vs-up266-rel264.raw`](rel264-vs-up266-rel264.raw) raw results

<details><summary>What a pass covers, and what these tests never cover</summary>

## What a pass covers

PASS (or a passing count) means only that these tests passed, in these environments, for the builds named above. It is not a statement that the build works.

- **Tests measured:** appimage_is_executable_file, environment_started, f12_toggle, f12_toggle_with_saved_window_larger_than_screen, fake_input_offered, game_launches, game_window_centred, gets_focus, has_frame, input_tool_present, key_repeat_off, observe_stage_agrees, render_device, saved_window_size_restored, screenshot_support, splash_centred, splash_has_no_title_bar, title_menu_is_displayed, title_menu_item_can_be_clicked, title_menu_responds_to_keys, window_fits_screen, window_size_as_requested
- **Windows measured:** splash (no title bar, centred); game window (renders, title bar, centred, focus, size, keys, click, F12, F12 big)
- **Where:** 19 environment(s): Arch · KWin 6.8.4 · XWayland; Arch · KWin 6.8.4 · Wayland; Arch · Marco 1.29.0 · X11; Arch · Muffin 6.8.6 · X11; Arch · Mutter 51.2 · XWayland; Arch · Mutter 51.2 · Wayland; Arch · Openbox 3.6.1 · X11; Arch · Sway 1.12 · XWayland; Arch · Sway 1.12 · Wayland; Arch · Weston 15.0.1 · XWayland; Arch · Weston 15.0.1 · Wayland; Arch · Xfwm4 4.20.0 · X11; Debian 12 · KWin 5.27.5 · X11; Debian 12 · Mutter 43.8 · X11; Fedora 44 · Openbox 3.6.1 · X11; Ubuntu 26.04 · GNOME 50.1 · XWayland; Ubuntu 26.04 · GNOME 50.1 · Wayland; Ubuntu 26.04 · Openbox 3.6.1 · X11; Ubuntu 26.04, no libdecor plugins · GNOME 50.1 · Wayland
- **Hosts:** Docker images wayland/arch/stages/debian/fedora/ubuntu, software rendering

**Never covered by these tests, whatever the result:**

- gameplay beyond the title menu: flying, docking, trading, saving and loading ([stickleprojects/oolite#49](https://github.com/stickleprojects/oolite/issues/49))
- networking and HTTPS, e.g. the Expansions Manager's downloads
- sound (the containers have no sound device)
- GPU rendering: containers render in software, llvmpipe ([stickleprojects/oolite#48](https://github.com/stickleprojects/oolite/issues/48))
- real desktops and hardware, unless a host-* environment is listed above ([stickleprojects/oolite#13](https://github.com/stickleprojects/oolite/issues/13))
- host distributions other than the test images the environments run in

</details>

## Verdict detail

- rel264 fails on: Arch · Mutter 51.2 · Wayland (splash no title bar); Arch · Weston 15.0.1 · Wayland (splash no title bar); Ubuntu 26.04 · GNOME 50.1 · Wayland (splash no title bar); Ubuntu 26.04, no libdecor plugins · GNOME 50.1 · Wayland (splash no title bar)
- Not in this run (not asked for): Arch · KWin · XWayland
- Failed measured criteria: rel264 12
- Runs with every measured criterion passing: rel264 45/57 (FAIL)

## Window decorations loaded

In all 19 environment/build pairs, in every run, the game had loaded libdecor plugin `none` once its window was up, and no GTK library from the host ([stickleprojects/oolite#98](https://github.com/stickleprojects/oolite/issues/98)). `none`: no plugin (libdecor-rs has none).

## Runs with every measured criterion passing

A run counts only if all its measured criteria passed; unmeasured or skipped tests do not count as failures. Each cell is runs passed / runs measured, then PASS or FAIL.

| desktop | screen | rel264 |
|---|---|---|
| Arch · KWin 6.8.4 · XWayland | 1920x1080 | 3/3 (PASS) |
| Arch · KWin 6.8.4 · Wayland | 1920x1080 | 3/3 (PASS) |
| Arch · Marco 1.29.0 · X11 | 1920x1080 | 3/3 (PASS) |
| Arch · Muffin 6.8.6 · X11 | 1920x1080 | 3/3 (PASS) |
| Arch · Mutter 51.2 · XWayland | 1920x1080 | 3/3 (PASS) |
| Arch · Mutter 51.2 · Wayland | 1920x1080 | 0/3 (FAIL) |
| Arch · Openbox 3.6.1 · X11 | 1920x1080 | 3/3 (PASS) |
| Arch · Sway 1.12 · XWayland | 1920x1080 | 3/3 (PASS) |
| Arch · Sway 1.12 · Wayland | 1920x1080 | 3/3 (PASS) |
| Arch · Weston 15.0.1 · XWayland | 1920x1080 | 3/3 (PASS) |
| Arch · Weston 15.0.1 · Wayland | 1920x1080 | 0/3 (FAIL) |
| Arch · Xfwm4 4.20.0 · X11 | 1920x1080 | 3/3 (PASS) |
| Debian 12 · KWin 5.27.5 · X11 | 1920x1080 | 3/3 (PASS) |
| Debian 12 · Mutter 43.8 · X11 | 1920x1080 | 3/3 (PASS) |
| Fedora 44 · Openbox 3.6.1 · X11 | 1920x1080 | 3/3 (PASS) |
| Ubuntu 26.04 · GNOME 50.1 · XWayland | 1920x1080 | 3/3 (PASS) |
| Ubuntu 26.04 · GNOME 50.1 · Wayland | 1920x1080 | 0/3 (FAIL) |
| Ubuntu 26.04 · Openbox 3.6.1 · X11 | 1920x1080 | 3/3 (PASS) |
| Ubuntu 26.04, no libdecor plugins · GNOME 50.1 · Wayland | 1920x1080 | 0/3 (FAIL) |

<details><summary>Per-test detail: what ran where</summary>

## What ran where

Each cell is runs passed / runs measured, then PASS or FAIL; – = not run, see the reasons below.

| environment | appimage_is_executable_file | environment_started | f12_toggle | f12_toggle_with_saved_window_larger_than_screen | fake_input_offered | game_launches | game_window_centred | gets_focus | has_frame | input_tool_present | key_repeat_off | observe_stage_agrees | render_device | saved_window_size_restored | screenshot_support | splash_centred | splash_has_no_title_bar | title_menu_is_displayed | title_menu_item_can_be_clicked | title_menu_responds_to_keys | window_fits_screen | window_size_as_requested |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Arch · KWin 6.8.4 · XWayland | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) |
| Arch · KWin 6.8.4 · Wayland | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) |
| Arch · Marco 1.29.0 · X11 | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) |
| Arch · Muffin 6.8.6 · X11 | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) |
| Arch · Mutter 51.2 · XWayland | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) |
| Arch · Mutter 51.2 · Wayland | 1/1 (PASS) | 1/1 (PASS) | 0/3 (FAIL) | 0/3 (FAIL) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 0/3 (FAIL) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) |
| Arch · Openbox 3.6.1 · X11 | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) |
| Arch · Sway 1.12 · XWayland | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) |
| Arch · Sway 1.12 · Wayland | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) |
| Arch · Weston 15.0.1 · XWayland | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) |
| Arch · Weston 15.0.1 · Wayland | 1/1 (PASS) | 1/1 (PASS) | 0/3 (FAIL) | 0/3 (FAIL) | 1/1 (PASS) | 3/3 (PASS) | – | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | – | 0/3 (FAIL) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) |
| Arch · Xfwm4 4.20.0 · X11 | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) |
| Debian 12 · KWin 5.27.5 · X11 | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) |
| Debian 12 · Mutter 43.8 · X11 | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) |
| Fedora 44 · Openbox 3.6.1 · X11 | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) |
| Ubuntu 26.04 · GNOME 50.1 · XWayland | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) |
| Ubuntu 26.04 · GNOME 50.1 · Wayland | 1/1 (PASS) | 1/1 (PASS) | 0/3 (FAIL) | 0/3 (FAIL) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 0/3 (FAIL) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) |
| Ubuntu 26.04 · Openbox 3.6.1 · X11 | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) |
| Ubuntu 26.04, no libdecor plugins · GNOME 50.1 · Wayland | 1/1 (PASS) | 1/1 (PASS) | 0/3 (FAIL) | 0/3 (FAIL) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 0/3 (FAIL) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) |

**Not run, and why:**

- NOT APPLICABLE: window position is not a supported feature here. On native Wayland a client cannot position its own window, and weston-native places every new window at random; Oolite saves only its window size, never its position: game_window_centred (weston-native); splash_centred (weston-native)

</details>

## What cannot be tested where

Tests an environment cannot measure, from this run's skip reasons (NOT TESTED, a choice of the run, is not listed). A limit that is fixed drops off this table by itself. See LESSONS.md and the issues for each.

| test | Arch · Weston 15.0.1 · Wayland | measured in |
|---|---|---|
| game_window_centred | L1 | 18 of 19 environments |
| splash_centred | L1 | 18 of 19 environments |

- **L1** NOT APPLICABLE: window position is not a supported feature here. On native Wayland a client cannot position its own window, and this environment places every new window at random; Oolite saves only its window size, never its position


Generated by uitest + verdict (python3 stdlib, deterministic). Centring tolerance 40 px, MINRUNS 10 (live desktop: 5). Rows: OS, then window manager and version, then session, as in the desktop matrix; live desktop last.
