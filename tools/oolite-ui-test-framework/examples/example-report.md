# EXAMPLE – a real run: Window-manager matrix

The report of a real single-build run on 2026-12-07 (PR #103), rendered again from its raw file by the current report code, kept
here as an example of every section. The machine's Environment section is left out.

## Purpose

#45 final (PR #103): every test (F12 included) on every Docker environment with the 1.93.1-264 release AppImage, 3 runs each, on the branch's final code.

### Builds

| label | AppImage | sha256 (short) | note |
|---|---|---|---|
| rel264 (control) | Oolite-1.93.1-264-deployment-x86_64.AppImage | c423f330c2e1 |  |

## Headline

- rel264 fails on: gnome 50.1 (Wayland native, Ubuntu 26.04) splash_bare; weston 15.0.1 (Wayland native) splash_bare
- Failed measured criteria: rel264 6
- Runs with every measured criterion passing: rel264 45/51 (FAIL)

## What a pass covers

PASS (or a passing count) means only that these tests passed, in these environments, for the builds named above. It is not a statement that the build works.

- **Tests measured:** appimage_is_executable_file, environment_started, f12_toggle, f12_toggle_with_saved_window_larger_than_screen, fake_input_offered, game_launches, game_window_centred, gets_focus, has_frame, input_tool_present, key_repeat_off, render_device, saved_window_size_restored, screenshot_support, splash_centred, splash_has_no_title_bar, title_menu_is_displayed, title_menu_item_can_be_clicked, title_menu_responds_to_keys, window_fits_screen, window_size_as_requested
- **Windows measured:** splash (no title bar, centred); game window (renders, title bar, centred, focus, size, keys, click, F12, F12 big)
- **Where:** 17 environment(s): gnome 50.1 (XWayland, Ubuntu 26.04), gnome 50.1 (Wayland native, Ubuntu 26.04), kwin 5.27.5 (X11), kwin 6.8.4 (XWayland), kwin 6.8.4 (Wayland native), marco 1.29.0 (X11), muffin 6.6.3 (X11), mutter 43.8 (X11), mutter 51.2 (XWayland), openbox 3.6.1 (X11), openbox 3.6.1 (X11, Fedora 44), openbox 3.6.1 (X11, Ubuntu 26.04), sway 1.12 (XWayland), sway 1.12 (Wayland native), weston 15.0.1 (XWayland), weston 15.0.1 (Wayland native), xfwm4 4.20.0 (X11)
- **Hosts:** Docker images stages/debian/wayland/arch/fedora/ubuntu, software rendering

**Never covered by these tests, whatever the result:**

- gameplay beyond the title menu: flying, docking, trading, saving and loading (#49)
- networking and HTTPS, e.g. the Expansions Manager's downloads
- sound (the containers have no sound device)
- GPU rendering: containers render in software, llvmpipe (#48)
- real desktops and hardware, unless a host-* environment is listed above (#13)
- host distributions other than the test images the environments run in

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
| Arch | Muffin 6.6.3 | X11 | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ |
| Arch | Mutter 51.2 | XWayland | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ |
| Arch | Openbox 3.6.1 | X11 | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ |
| Arch | Sway 1.12 | XWayland | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ |
| Arch | Sway 1.12 | Wayland | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ |
| Arch | Weston 15.0.1 | XWayland | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | ❓ ¹ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ |
| Arch | Weston 15.0.1 | Wayland | 3/3 ✅ | 3/3 ✅ | ❓ ² | 0/3 ❌ ³ | ➖ ⁴ | 3/3 ✅ | ➖ ⁴ | ❓ ¹ | 3/3 ✅ | ❓ ⁵ | ❓ ⁶ | ❓ ⁷ | ❓ ⁷ |
| Arch | Xfwm4 4.20.0 | X11 | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ |
| Debian 12 | KWin 5.27.5 | X11 | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 2/3 ❌ ⁸ | 3/3 ✅ | 3/3 ✅ |
| Debian 12 | Mutter 43.8 | X11 | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ |
| Fedora 44 | Openbox 3.6.1 | X11 | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ |
| Ubuntu 26.04 | GNOME 50.1 | XWayland | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ |
| Ubuntu 26.04 | GNOME 50.1 | Wayland | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 0/3 ❌ ⁹ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 0/3 ❌ ¹⁰ | 0/3 ❌ ¹⁰ |
| Ubuntu 26.04 | Openbox 3.6.1 | X11 | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ |

**Notes**

¹ NOT MEASURABLE: keyboard focus cannot be observed in this environment  
² NOT MEASURABLE: no screenshot support in this environment  
³ Splash has a title bar on Weston Wayland, as on GNOME Wayland. It passes with the C libdecor and the host's decoration plugin (#98). ([OoliteProject/oolite#793](https://github.com/OoliteProject/oolite/issues/793))  
⁴ Weston places each new native Wayland window at random and the game cannot choose its position, so centring is not a feature there (see docs/weston.md).  
⁵ NOT MEASURABLE: injected keys do not reach the game in weston-native  
⁶ NOT MEASURABLE: injected mouse clicks do not reach the game in weston-native  
⁷ F12 does not return to a window on Weston Wayland, as on GNOME Wayland. It passes 3/3 with the C libdecor and the host's decoration plugin (#98). ([OoliteProject/oolite#793](https://github.com/OoliteProject/oolite/issues/793))  
⁸ A click on KWin X11 sometimes leaves the highlight where it was (1 run in 3). ([#106](https://github.com/stickleprojects/oolite/issues/106))  
⁹ Splash has a title bar on GNOME Wayland: the bundled libdecor-rs ignores the request to hide the splash window's frame. Proven: with libdecor-rs replaced by the C libdecor 0.2.5 it passes 3/3, but that build loaded the host's own decoration plugin, so it is not yet a fix the AppImage can ship (#98). Workaround: SDL_VIDEODRIVER=x11 (the XWayland row). ([OoliteProject/oolite#793](https://github.com/OoliteProject/oolite/issues/793))  
¹⁰ F12 does not return to a window on GNOME Wayland: on the second F12 mutter keeps the window full screen. The cause is libdecor-rs, proven the same way (3/3 with the C libdecor and the host's decoration plugin). Workaround: SDL_VIDEODRIVER=x11. ([OoliteProject/oolite#793](https://github.com/OoliteProject/oolite/issues/793))  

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

Generated by uitest + verdict (python3 stdlib, deterministic). Centring tolerance 40 px, MINRUNS 3 (live desktop: 3). Rows: WM / compositor family A-Z, then version, then session; live desktop last.

## Runs with every measured criterion passing

A run counts only if all its measured criteria passed; unmeasured or skipped tests do not count as failures. Each cell is runs passed / runs measured, then PASS or FAIL.

| WM / compositor | screen | rel264 |
|---|---|---|
| gnome-wayland-native | 1920x1080 | 0/3 (FAIL) |
| gnome-wayland-x11 | 1920x1080 | 3/3 (PASS) |
| kwin | 1920x1080 | 3/3 (PASS) |
| kwin-native | 1920x1080 | 3/3 (PASS) |
| kwin-xwayland | 1920x1080 | 3/3 (PASS) |
| marco | 1920x1080 | 3/3 (PASS) |
| muffin | 1920x1080 | 3/3 (PASS) |
| mutter | 1920x1080 | 3/3 (PASS) |
| mutter-xwayland | 1920x1080 | 3/3 (PASS) |
| openbox | 1920x1080 | 3/3 (PASS) |
| openbox-fedora | 1920x1080 | 3/3 (PASS) |
| openbox-ubuntu | 1920x1080 | 3/3 (PASS) |
| sway-native | 1920x1080 | 3/3 (PASS) |
| sway-xwayland | 1920x1080 | 3/3 (PASS) |
| weston-native | 1920x1080 | 0/3 (FAIL) |
| weston-xwayland | 1920x1080 | 3/3 (PASS) |
| xfwm4 | 1920x1080 | 3/3 (PASS) |

## What ran where

Each cell is runs passed / runs measured, then PASS or FAIL; – = not run, see the reasons below.

| environment | appimage_is_executable_file | environment_started | f12_toggle | f12_toggle_with_saved_window_larger_than_screen | fake_input_offered | game_launches | game_window_centred | gets_focus | has_frame | input_tool_present | key_repeat_off | render_device | saved_window_size_restored | screenshot_support | splash_centred | splash_has_no_title_bar | title_menu_is_displayed | title_menu_item_can_be_clicked | title_menu_responds_to_keys | window_fits_screen | window_size_as_requested |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| gnome 50.1 (XWayland, Ubuntu 26.04) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) |
| gnome 50.1 (Wayland native, Ubuntu 26.04) | 1/1 (PASS) | 1/1 (PASS) | 0/3 (FAIL) | 0/3 (FAIL) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 0/3 (FAIL) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) |
| kwin 5.27.5 (X11) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 2/3 (FAIL) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) |
| kwin 6.8.4 (XWayland) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) |
| kwin 6.8.4 (Wayland native) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) |
| marco 1.29.0 (X11) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) |
| muffin 6.6.3 (X11) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) |
| mutter 43.8 (X11) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) |
| mutter 51.2 (XWayland) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) |
| openbox 3.6.1 (X11) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) |
| openbox 3.6.1 (X11, Fedora 44) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) |
| openbox 3.6.1 (X11, Ubuntu 26.04) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) |
| sway 1.12 (XWayland) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) |
| sway 1.12 (Wayland native) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) |
| weston 15.0.1 (XWayland) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | – | 3/3 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) |
| weston 15.0.1 (Wayland native) | 1/1 (PASS) | 1/1 (PASS) | – | – | 1/1 (PASS) | 3/3 (PASS) | – | – | 3/3 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | – | 0/3 (FAIL) | – | – | – | 3/3 (PASS) | 3/3 (PASS) |
| xfwm4 4.20.0 (X11) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) |

**Not run, and why:**

- NOT APPLICABLE: window position is not a supported feature here. On native Wayland a client cannot position its own window, and weston-native places every new window at random; Oolite saves only its window size, never its position: game_window_centred (weston-native); splash_centred (weston-native)
- NOT MEASURABLE: injected keys do not reach the game in weston-native: f12_toggle (weston-native); f12_toggle_with_saved_window_larger_than_screen (weston-native); title_menu_responds_to_keys (weston-native)
- NOT MEASURABLE: injected mouse clicks do not reach the game in weston-native: title_menu_item_can_be_clicked (weston-native)
- NOT MEASURABLE: keyboard focus cannot be observed in this environment: gets_focus (weston-native, weston-xwayland)
- NOT MEASURABLE: no screenshot support in this environment: title_menu_is_displayed (weston-native)

## What cannot be tested where

Tests an environment cannot measure, from this run's skip reasons (NOT TESTED, a choice of the run, is not listed). A limit that is fixed drops off this table by itself. See LESSONS.md and the issues for each.

| test | weston 15.0.1 (XWayland) | weston 15.0.1 (Wayland native) | measured in |
|---|---|---|---|
| f12_toggle |  | L2 | 16 of 17 environments |
| f12_toggle_with_saved_window_larger_than_screen |  | L2 | 16 of 17 environments |
| game_window_centred |  | L1 | 16 of 17 environments |
| gets_focus | L4 | L4 | 15 of 17 environments |
| splash_centred |  | L1 | 16 of 17 environments |
| title_menu_is_displayed |  | L5 | 16 of 17 environments |
| title_menu_item_can_be_clicked |  | L3 | 16 of 17 environments |
| title_menu_responds_to_keys |  | L2 | 16 of 17 environments |

- **L1** NOT APPLICABLE: window position is not a supported feature here. On native Wayland a client cannot position its own window, and this environment places every new window at random; Oolite saves only its window size, never its position
- **L2** NOT MEASURABLE: injected keys do not reach the game in this environment
- **L3** NOT MEASURABLE: injected mouse clicks do not reach the game in this environment
- **L4** NOT MEASURABLE: keyboard focus cannot be observed in this environment
- **L5** NOT MEASURABLE: no screenshot support in this environment

## Outcomes (control `rel264` v candidate, per cell)
- **WORKS** tested, both pass every criterion. **FIXED** control fails, candidate passes (significant). **STILL BROKEN** both fail the same criterion. **REGRESSED** control passes, candidate fails (significant).
- **SUSPECT** candidate fails where control passes, too few runs to be sure. **NEEDS MORE RUNS** nothing failed but fewer than MINRUNS runs (or too few to be significant). **NOT MEASURABLE** this criterion cannot be observed here (NA). **NOT TESTED** the environment was not run (reason given).
- NA / not tested is never a failure. One-sided exact Fisher test, alpha 0.05. Exit code 1 only if a candidate () is REGRESSED.


## Results per cell and criterion

| WM / compositor | where | session | screen | build | outcome | detail |
|---|---|---|---|---|---|---|

## Machine-readable outcomes

```
```

Candidates REGRESSED: 0
