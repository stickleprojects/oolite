# Window-manager matrix: rel264-vs-up266-10runs

## Purpose

Overnight 2026-12-10: the 1.93.1-264 release (libdecor-rs 0.1.2) against upstream 1.93.1-266 (libdecor-rs 0.1.3), 10 runs on the three native Wayland desktops where 264 fails (splash title bar, F12; OoliteProject/oolite#793), every test with F12, at 1920x1080. Confirms the 3-run result of 2026-12-09 with enough runs for a verdict.

### Builds

| label | AppImage | sha256 (short) | note |
|---|---|---|---|
| rel264 (control) | Oolite-1.93.1-264-deployment-x86_64.AppImage | c423f330c2e1 |  |
| up266 | Oolite-1.93.1-266-deployment-x86_64.AppImage | 892e63a06d31 |  |

## Headline

- **up266**: **PASS** (1 STILL BROKEN, 2 FIXED)
  - FIXED: gnome 50.1 (Wayland native, Ubuntu 26.04) (splash_bare control failed in 10 of 10 runs, candidate in none of 10 (p=5.41e-06); game window F12 big control failed in 9 of 10 runs, candidate in none of 10 (p=5.95e-05)); mutter 51.2 (Wayland native, Arch) (splash_bare control failed in 10 of 10 runs, candidate in none of 10 (p=5.41e-06); game window F12 big control failed in 10 of 10 runs, candidate in none of 10 (p=5.41e-06))
  - STILL BROKEN: weston 15.0.1 (Wayland native) (renders fails in both (failed in 1 of 10 runs, control in 1 of 10))
- rel264 (control) fails on: gnome 50.1 (Wayland native, Ubuntu 26.04) splash_bare; mutter 51.2 (Wayland native, Arch) splash_bare; weston 15.0.1 (Wayland native) splash_bare+renders
- Not in this run (not asked for): marco, xfwm4, openbox, openbox-fedora, openbox-ubuntu, muffin, kwin, mutter, kwin-xwayland, kwin-xwayland-headed, kwin-native, sway-xwayland, sway-native, mutter-xwayland, weston-xwayland, gnome-wayland-native-noplugins, gnome-wayland-x11
- Failed measured criteria: rel264 30, up266 1
- Control failures are baseline results, not candidate failures; pytest's failed count includes tests from both builds.
- Runs with every measured criterion passing: rel264 0/30 (FAIL), up266 29/30 (FAIL)

## What a pass covers

PASS (or a passing count) means only that these tests passed, in these environments, for the builds named above. It is not a statement that the build works.

- **Tests measured:** appimage_is_executable_file, environment_started, f12_toggle, f12_toggle_with_saved_window_larger_than_screen, fake_input_offered, game_launches, game_window_centred, gets_focus, has_frame, input_tool_present, key_repeat_off, observe_stage_agrees, render_device, saved_window_size_restored, screenshot_support, splash_centred, splash_has_no_title_bar, title_menu_is_displayed, title_menu_item_can_be_clicked, title_menu_responds_to_keys, window_fits_screen, window_size_as_requested
- **Windows measured:** splash (no title bar, centred); game window (renders, title bar, centred, focus, size, keys, click, F12, F12 big)
- **Where:** 3 environment(s): gnome 50.1 (Wayland native, Ubuntu 26.04), mutter 51.2 (Wayland native, Arch), weston 15.0.1 (Wayland native)
- **Hosts:** Docker images stages/wayland, software rendering

**Never covered by these tests, whatever the result:**

- gameplay beyond the title menu: flying, docking, trading, saving and loading (#49)
- networking and HTTPS, e.g. the Expansions Manager's downloads
- sound (the containers have no sound device)
- GPU rendering: containers render in software, llvmpipe (#48)
- real desktops and hardware, unless a host-* environment is listed above (#13)
- host distributions other than the test images the environments run in

## Desktop matrix

**Build `rel264` (control)**

| Key | |
|---|---|
| ✅ every run passed | ❌ at least one run failed |
| ➖ not applicable (not a feature there) | ❓ not measurable (a gap in the test tools) |
| not run: the environment or the test did not run | `3/3` = runs passed / runs measured |
| ¹ ² … = see the notes under the table |  |

| OS | Window manager | Session | start |  |  | splash |  | game window |  |  |  |  |  |  |  |
|---|---|---|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|
| | | | **prereqs** | **launch** | **renders** | **no title bar** | **centred** | **title bar** | **centred** | **focus** | **size** | **keys** | **click** | **F12** | **F12 big** |
| Arch | Mutter 51.2 | Wayland | 10/10 ✅ | 10/10 ✅ | 10/10 ✅ | 0/10 ❌ ¹ | 10/10 ✅ | 10/10 ✅ | 10/10 ✅ | 10/10 ✅ | 10/10 ✅ | 10/10 ✅ | 10/10 ✅ | 0/10 ❌ ² | 0/10 ❌ ² |
| Arch | Weston 15.0.1 | Wayland | 10/10 ✅ | 10/10 ✅ | 9/10 ❌ | 1/10 ❌ ³ | ➖ ⁴ | 10/10 ✅ | ➖ ⁴ | 10/10 ✅ | 10/10 ✅ | 10/10 ✅ | 10/10 ✅ | 0/10 ❌ ⁵ | 0/10 ❌ ⁵ |
| Ubuntu 26.04 | GNOME 50.1 | Wayland | 10/10 ✅ | 10/10 ✅ | 10/10 ✅ | 0/10 ❌ ¹ | 10/10 ✅ | 10/10 ✅ | 10/10 ✅ | 10/10 ✅ | 10/10 ✅ | 10/10 ✅ | 10/10 ✅ | 0/10 ❌ ² | 1/10 ❌ ² |

**Notes**

¹ Splash has a title bar on GNOME Wayland: the bundled libdecor-rs ignores the request to hide the splash window's frame. Proven: with libdecor-rs replaced by the C libdecor 0.2.5 it passes 3/3, but that build loaded the host's own decoration plugin, so it is not yet a fix the AppImage can ship (#98). Workaround: SDL_VIDEODRIVER=x11 (the XWayland row). ([OoliteProject/oolite#793](https://github.com/OoliteProject/oolite/issues/793))  
² F12 does not return to a window on GNOME Wayland: on the second F12 mutter keeps the window full screen. The cause is libdecor-rs, proven the same way (3/3 with the C libdecor and the host's decoration plugin). Workaround: SDL_VIDEODRIVER=x11. ([OoliteProject/oolite#793](https://github.com/OoliteProject/oolite/issues/793))  
³ Splash has a title bar on Weston Wayland, as on GNOME Wayland. It passes with the C libdecor and the host's decoration plugin (#98). ([OoliteProject/oolite#793](https://github.com/OoliteProject/oolite/issues/793))  
⁴ Weston places each new native Wayland window at random and the game cannot choose its position, so centring is not a feature there (see docs/weston.md).  
⁵ F12 does not return to a window on Weston Wayland, as on GNOME Wayland. It passes 3/3 with the C libdecor and the host's decoration plugin (#98). ([OoliteProject/oolite#793](https://github.com/OoliteProject/oolite/issues/793))  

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

**Build `up266` (candidate)**

| Key | |
|---|---|
| ✅ every run passed | ❌ at least one run failed |
| ➖ not applicable (not a feature there) | ❓ not measurable (a gap in the test tools) |
| not run: the environment or the test did not run | `3/3` = runs passed / runs measured |
| ¹ ² … = see the notes under the table |  |

| OS | Window manager | Session | start |  |  | splash |  | game window |  |  |  |  |  |  |  |
|---|---|---|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|
| | | | **prereqs** | **launch** | **renders** | **no title bar** | **centred** | **title bar** | **centred** | **focus** | **size** | **keys** | **click** | **F12** | **F12 big** |
| Arch | Mutter 51.2 | Wayland | 10/10 ✅ | 10/10 ✅ | 10/10 ✅ | 10/10 ✅ | 10/10 ✅ | 10/10 ✅ | 10/10 ✅ | 10/10 ✅ | 10/10 ✅ | 10/10 ✅ | 10/10 ✅ | 10/10 ✅ | 10/10 ✅ |
| Arch | Weston 15.0.1 | Wayland | 10/10 ✅ | 10/10 ✅ | 9/10 ❌ | 10/10 ✅ | ➖ ¹ | 10/10 ✅ | ➖ ¹ | 10/10 ✅ | 10/10 ✅ | 10/10 ✅ | 10/10 ✅ | 10/10 ✅ | 10/10 ✅ |
| Ubuntu 26.04 | GNOME 50.1 | Wayland | 10/10 ✅ | 10/10 ✅ | 10/10 ✅ | 10/10 ✅ | 10/10 ✅ | 10/10 ✅ | 10/10 ✅ | 10/10 ✅ | 10/10 ✅ | 10/10 ✅ | 10/10 ✅ | 10/10 ✅ | 10/10 ✅ |

**Notes**

¹ Weston places each new native Wayland window at random and the game cannot choose its position, so centring is not a feature there (see docs/weston.md).  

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

## Window decorations loaded

Which libdecor plugin the game had loaded once its window was up, with the number of runs, and whether a GTK library from the host was loaded into the game (#98). `none`: no plugin (libdecor-rs has none). `:bundled` = from the AppImage, `:host` = from the system.

| environment | build | libdecor plugin (runs) | host GTK loaded | runs |
|---|---|---|---|---|
| gnome 50.1 (Wayland native, Ubuntu 26.04) | rel264 | none (10) | no | 10 |
| gnome 50.1 (Wayland native, Ubuntu 26.04) | up266 | none (10) | no | 10 |
| mutter 51.2 (Wayland native, Arch) | rel264 | none (10) | no | 10 |
| mutter 51.2 (Wayland native, Arch) | up266 | none (10) | no | 10 |
| weston 15.0.1 (Wayland native) | rel264 | none (10) | no | 10 |
| weston 15.0.1 (Wayland native) | up266 | none (10) | no | 10 |

## Coverage: `up266` v control `rel264`

| WM / compositor | where | session | screen | runs per build | has_frame | gets_focus | splash_centred | splash_has_no_title_bar | game_window_centred | title_menu_is_displayed | f12_toggle | note |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| gnome 50.1 (Wayland native, Ubuntu 26.04) | docker | Wayland native, Ubuntu 26.04 | 1920x1080 | rel264 10, up266 10 | WORKS | WORKS | WORKS | FIXED | WORKS | WORKS | WORKS |  |
| mutter 51.2 (Wayland native, Arch) | docker | Wayland native, Arch | 1920x1080 | rel264 10, up266 10 | WORKS | WORKS | WORKS | FIXED | WORKS | WORKS | WORKS |  |
| weston 15.0.1 (Wayland native) | docker | Wayland native | 1920x1080 | rel264 10, up266 10 | WORKS | WORKS | NOT MEASURABLE | FIXED | NOT MEASURABLE | STILL BROKEN | WORKS | renders fails in both (failed in 1 of 10 runs, control in 1 of 10) |

## Environment

```
== rel264 (/mnt/Ext4Data/code/oolite/tools/oolite-ui-test-framework/results/overnight-20261210/rel264-vs-up266-10runs-rel264.raw)
date             2026-12-10T14:39Z
distro           Ubuntu 26.04.1 LTS
kernel           7.0.0-44-generic
arch             x86_64
desktop          MATE
session_type     x11
display          DISPLAY=:0 WAYLAND_DISPLAY=unset
x_window_manager Metacity (Marco)
gpu              VGA compatible controller: Intel Corporation WhiskeyLake-U GT2 [UHD Graphics 620] (rev 02)
gpu_driver       i915 (card1)
gl_renderer      Mesa Intel(R) UHD Graphics 620 (WHL GT2)
sdl_video_driver x11 for X11/XWayland rows, wayland for native rows (set per environment)
docker           Docker version 29.1.3, build 29.1.3-0ubuntu4.1
python3          3.14.4
uitest_version   1.77.1a-3314-g3bd5a1dff-dirty

purpose: Overnight 2026-12-10: the 1.93.1-264 release (libdecor-rs 0.1.2) against upstream 1.93.1-266 (libdecor-rs 0.1.3), 10 runs on the three native Wayland desktops where 264 fails (splash title bar, F12; OoliteProject/oolite#793), every test with F12, at 1920x1080. Confirms the 3-run result of 2026-12-09 with enough runs for a verdict.
build rel264: Oolite-1.93.1-264-deployment-x86_64.AppImage

== up266 (/mnt/Ext4Data/code/oolite/tools/oolite-ui-test-framework/results/overnight-20261210/rel264-vs-up266-10runs-up266.raw)
date             2026-12-10T17:11Z
distro           Ubuntu 26.04.1 LTS
kernel           7.0.0-44-generic
arch             x86_64
desktop          MATE
session_type     x11
display          DISPLAY=:0 WAYLAND_DISPLAY=unset
x_window_manager Metacity (Marco)
gpu              VGA compatible controller: Intel Corporation WhiskeyLake-U GT2 [UHD Graphics 620] (rev 02)
gpu_driver       i915 (card1)
gl_renderer      Mesa Intel(R) UHD Graphics 620 (WHL GT2)
sdl_video_driver x11 for X11/XWayland rows, wayland for native rows (set per environment)
docker           Docker version 29.1.3, build 29.1.3-0ubuntu4.1
python3          3.14.4
uitest_version   1.77.1a-3314-g3bd5a1dff-dirty

purpose: Overnight 2026-12-10: the 1.93.1-264 release (libdecor-rs 0.1.2) against upstream 1.93.1-266 (libdecor-rs 0.1.3), 10 runs on the three native Wayland desktops where 264 fails (splash title bar, F12; OoliteProject/oolite#793), every test with F12, at 1920x1080. Confirms the 3-run result of 2026-12-09 with enough runs for a verdict.
build up266: Oolite-1.93.1-266-deployment-x86_64.AppImage
```

Generated by uitest + verdict (python3 stdlib, deterministic). Centring tolerance 40 px, MINRUNS 10 (live desktop: 5). Rows: WM / compositor family A-Z, then version, then session; live desktop last.

## Runs with every measured criterion passing

A run counts only if all its measured criteria passed; unmeasured or skipped tests do not count as failures. Each cell is runs passed / runs measured, then PASS or FAIL.

| WM / compositor | screen | rel264 | up266 |
|---|---|---|---|
| gnome-wayland-native | 1920x1080 | 0/10 (FAIL) | 10/10 (PASS) |
| mutter-native | 1920x1080 | 0/10 (FAIL) | 10/10 (PASS) |
| weston-native | 1920x1080 | 0/10 (FAIL) | 9/10 (FAIL) |

## What ran where

Each cell is runs passed / runs measured, then PASS or FAIL; – = not run, see the reasons below.

**rel264**

| environment | appimage_is_executable_file | environment_started | f12_toggle | f12_toggle_with_saved_window_larger_than_screen | fake_input_offered | game_launches | game_window_centred | gets_focus | has_frame | input_tool_present | key_repeat_off | observe_stage_agrees | render_device | saved_window_size_restored | screenshot_support | splash_centred | splash_has_no_title_bar | title_menu_is_displayed | title_menu_item_can_be_clicked | title_menu_responds_to_keys | window_fits_screen | window_size_as_requested |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| gnome 50.1 (Wayland native, Ubuntu 26.04) | 1/1 (PASS) | 1/1 (PASS) | 0/10 (FAIL) | 1/10 (FAIL) | 1/1 (PASS) | 10/10 (PASS) | 10/10 (PASS) | 10/10 (PASS) | 10/10 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 10/10 (PASS) | 1/1 (PASS) | 10/10 (PASS) | 1/1 (PASS) | 10/10 (PASS) | 0/10 (FAIL) | 10/10 (PASS) | 10/10 (PASS) | 10/10 (PASS) | 10/10 (PASS) | 10/10 (PASS) |
| mutter 51.2 (Wayland native, Arch) | 1/1 (PASS) | 1/1 (PASS) | 0/10 (FAIL) | 0/10 (FAIL) | 1/1 (PASS) | 10/10 (PASS) | 10/10 (PASS) | 10/10 (PASS) | 10/10 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 10/10 (PASS) | 1/1 (PASS) | 10/10 (PASS) | 1/1 (PASS) | 10/10 (PASS) | 0/10 (FAIL) | 10/10 (PASS) | 10/10 (PASS) | 10/10 (PASS) | 10/10 (PASS) | 10/10 (PASS) |
| weston 15.0.1 (Wayland native) | 1/1 (PASS) | 1/1 (PASS) | 0/10 (FAIL) | 0/10 (FAIL) | 1/1 (PASS) | 10/10 (PASS) | – | 10/10 (PASS) | 10/10 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 10/10 (PASS) | 1/1 (PASS) | 10/10 (PASS) | 1/1 (PASS) | – | 1/10 (FAIL) | 9/10 (FAIL) | 10/10 (PASS) | 10/10 (PASS) | 10/10 (PASS) | 10/10 (PASS) |

**up266**

| environment | appimage_is_executable_file | environment_started | f12_toggle | f12_toggle_with_saved_window_larger_than_screen | fake_input_offered | game_launches | game_window_centred | gets_focus | has_frame | input_tool_present | key_repeat_off | observe_stage_agrees | render_device | saved_window_size_restored | screenshot_support | splash_centred | splash_has_no_title_bar | title_menu_is_displayed | title_menu_item_can_be_clicked | title_menu_responds_to_keys | window_fits_screen | window_size_as_requested |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| gnome 50.1 (Wayland native, Ubuntu 26.04) | 1/1 (PASS) | 1/1 (PASS) | 10/10 (PASS) | 10/10 (PASS) | 1/1 (PASS) | 10/10 (PASS) | 10/10 (PASS) | 10/10 (PASS) | 10/10 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 10/10 (PASS) | 1/1 (PASS) | 10/10 (PASS) | 1/1 (PASS) | 10/10 (PASS) | 10/10 (PASS) | 10/10 (PASS) | 10/10 (PASS) | 10/10 (PASS) | 10/10 (PASS) | 10/10 (PASS) |
| mutter 51.2 (Wayland native, Arch) | 1/1 (PASS) | 1/1 (PASS) | 10/10 (PASS) | 10/10 (PASS) | 1/1 (PASS) | 10/10 (PASS) | 10/10 (PASS) | 10/10 (PASS) | 10/10 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 10/10 (PASS) | 1/1 (PASS) | 10/10 (PASS) | 1/1 (PASS) | 10/10 (PASS) | 10/10 (PASS) | 10/10 (PASS) | 10/10 (PASS) | 10/10 (PASS) | 10/10 (PASS) | 10/10 (PASS) |
| weston 15.0.1 (Wayland native) | 1/1 (PASS) | 1/1 (PASS) | 10/10 (PASS) | 10/10 (PASS) | 1/1 (PASS) | 10/10 (PASS) | – | 10/10 (PASS) | 10/10 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 10/10 (PASS) | 1/1 (PASS) | 10/10 (PASS) | 1/1 (PASS) | – | 10/10 (PASS) | 9/10 (FAIL) | 10/10 (PASS) | 10/10 (PASS) | 10/10 (PASS) | 10/10 (PASS) |

**Not run, and why:**

- NOT APPLICABLE: window position is not a supported feature here. On native Wayland a client cannot position its own window, and weston-native places every new window at random; Oolite saves only its window size, never its position: game_window_centred (weston-native); splash_centred (weston-native)

## What cannot be tested where

Tests an environment cannot measure, from this run's skip reasons (NOT TESTED, a choice of the run, is not listed). A limit that is fixed drops off this table by itself. See LESSONS.md and the issues for each.

| test | weston 15.0.1 (Wayland native) | measured in |
|---|---|---|
| game_window_centred | L1 | 2 of 3 environments |
| splash_centred | L1 | 2 of 3 environments |

- **L1** NOT APPLICABLE: window position is not a supported feature here. On native Wayland a client cannot position its own window, and this environment places every new window at random; Oolite saves only its window size, never its position

## Outcomes (control `rel264` v candidate, per cell)
- **WORKS** tested, both pass every criterion. **FIXED** control fails, candidate passes (significant). **STILL BROKEN** both fail the same criterion. **REGRESSED** control passes, candidate fails (significant).
- **SUSPECT** candidate fails where control passes, too few runs to be sure. **NEEDS MORE RUNS** nothing failed but fewer than MINRUNS runs (or too few to be significant). **NOT MEASURABLE** this criterion cannot be observed here (NA). **NOT TESTED** the environment was not run (reason given).
- NA / not tested is never a failure. One-sided exact Fisher test, alpha 0.05. Exit code 1 only if a candidate (up266) is REGRESSED.


## Results per cell and criterion

| WM / compositor | where | session | screen | build | outcome | detail |
|---|---|---|---|---|---|---|
| gnome 50.1 (Wayland native, Ubuntu 26.04) | docker | Wayland native, Ubuntu 26.04 | 1920x1080 | up266 | FIXED | splash_bare control failed in 10 of 10 runs, candidate in none of 10 (p=5.41e-06); game window F12 big control failed in 9 of 10 runs, candidate in none of 10 (p=5.95e-05) |
| mutter 51.2 (Wayland native, Arch) | docker | Wayland native, Arch | 1920x1080 | up266 | FIXED | splash_bare control failed in 10 of 10 runs, candidate in none of 10 (p=5.41e-06); game window F12 big control failed in 10 of 10 runs, candidate in none of 10 (p=5.41e-06) |
| weston 15.0.1 (Wayland native) | docker | Wayland native | 1920x1080 | up266 | STILL BROKEN | renders fails in both (failed in 1 of 10 runs, control in 1 of 10) |

## Machine-readable outcomes

```
gnome 50.1 (Wayland native, Ubuntu 26.04) | docker | Wayland native, Ubuntu 26.04 | 1920x1080 | up266 = FIXED
mutter 51.2 (Wayland native, Arch) | docker | Wayland native, Arch | 1920x1080 | up266 = FIXED
weston 15.0.1 (Wayland native) | docker | Wayland native | 1920x1080 | up266 = STILL BROKEN
```

no regressions
