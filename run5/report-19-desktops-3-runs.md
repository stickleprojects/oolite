# Window-manager matrix: rel264-vs-up266

## Purpose

Overnight 2026-12-09: the 1.93.1-264 release (libdecor-rs 0.1.2) against upstream 1.93.1-266 (libdecor-rs 0.1.3), every Docker desktop, 3 runs, every test with F12, at 1920x1080, with the fixed GNOME start (#128). The reference matrix for the #108 CI trial.

### Builds

| label | AppImage | sha256 (short) | note |
|---|---|---|---|
| rel264 (control) | Oolite-1.93.1-264-deployment-x86_64.AppImage | c423f330c2e1 |  |
| up266 | Oolite-1.93.1-266-deployment-x86_64.AppImage | 892e63a06d31 |  |

## Headline

- **up266**: **NEEDS MORE RUNS** (1 SUSPECT, 18 NEEDS MORE RUNS, 1 NOT TESTED)
  - SUSPECT: gnome 50.1 (XWayland, Ubuntu 26.04) (game window click failed in 1 of 3 runs, control in none of 3: rerun with more runs)
  - NOT TESTED: 1 environments (not requested)
- rel264 (control) fails on: gnome 50.1 (Wayland native, Ubuntu 26.04) splash_bare; gnome 50.1 (Wayland native, Ubuntu 26.04, no libdecor plugins) splash_bare; mutter 51.2 (Wayland native, Arch) splash_bare; weston 15.0.1 (Wayland native) splash_bare
- Failed measured criteria: rel264 12, up266 0
- Control failures are baseline results, not candidate failures; pytest's failed count includes tests from both builds.
- Runs with every measured criterion passing: rel264 45/57 (FAIL), up266 56/57 (FAIL)

## What a pass covers

PASS (or a passing count) means only that these tests passed, in these environments, for the builds named above. It is not a statement that the build works.

- **Tests measured:** appimage_is_executable_file, environment_started, f12_toggle, f12_toggle_with_saved_window_larger_than_screen, fake_input_offered, game_launches, game_window_centred, gets_focus, has_frame, input_tool_present, key_repeat_off, observe_stage_agrees, render_device, saved_window_size_restored, screenshot_support, splash_centred, splash_has_no_title_bar, title_menu_is_displayed, title_menu_item_can_be_clicked, title_menu_responds_to_keys, window_fits_screen, window_size_as_requested
- **Windows measured:** splash (no title bar, centred); game window (renders, title bar, centred, focus, size, keys, click, F12, F12 big)
- **Where:** 19 environment(s): gnome 50.1 (XWayland, Ubuntu 26.04), gnome 50.1 (Wayland native, Ubuntu 26.04), gnome 50.1 (Wayland native, Ubuntu 26.04, no libdecor plugins), kwin 5.27.5 (X11), kwin 6.8.4 (XWayland), kwin 6.8.4 (Wayland native), marco 1.29.0 (X11), muffin 6.8.6 (X11), mutter 43.8 (X11), mutter 51.2 (XWayland), mutter 51.2 (Wayland native, Arch), openbox 3.6.1 (X11), openbox 3.6.1 (X11, Fedora 44), openbox 3.6.1 (X11, Ubuntu 26.04), sway 1.12 (XWayland), sway 1.12 (Wayland native), weston 15.0.1 (XWayland), weston 15.0.1 (Wayland native), xfwm4 4.20.0 (X11)
- **Hosts:** Docker images stages/debian/wayland/arch/fedora/ubuntu, software rendering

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
| Arch | KWin 6.8.4 | XWayland | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ |
| Arch | KWin 6.8.4 | Wayland | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ |
| Arch | Marco 1.29.0 | X11 | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ |
| Arch | Muffin 6.8.6 | X11 | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ |
| Arch | Mutter 51.2 | XWayland | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ |
| Arch | Mutter 51.2 | Wayland | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ |
| Arch | Openbox 3.6.1 | X11 | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ |
| Arch | Sway 1.12 | XWayland | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ |
| Arch | Sway 1.12 | Wayland | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ |
| Arch | Weston 15.0.1 | XWayland | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ |
| Arch | Weston 15.0.1 | Wayland | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | ➖ ¹ | 3/3 ✅ | ➖ ¹ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ |
| Arch | Xfwm4 4.20.0 | X11 | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ |
| Debian 12 | KWin 5.27.5 | X11 | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ |
| Debian 12 | Mutter 43.8 | X11 | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ |
| Fedora 44 | Openbox 3.6.1 | X11 | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ |
| Ubuntu 26.04 | GNOME 50.1 | XWayland | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 2/3 ❌ | 3/3 ✅ | 3/3 ✅ |
| Ubuntu 26.04 | GNOME 50.1 | Wayland | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ |
| Ubuntu 26.04 | Openbox 3.6.1 | X11 | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ |
| Ubuntu 26.04, no libdecor plugins | GNOME 50.1 | Wayland | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ | 3/3 ✅ |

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
| gnome 50.1 (XWayland, Ubuntu 26.04) | rel264 | none (3) | no | 3 |
| gnome 50.1 (XWayland, Ubuntu 26.04) | up266 | none (3) | no | 3 |
| gnome 50.1 (Wayland native, Ubuntu 26.04) | rel264 | none (3) | no | 3 |
| gnome 50.1 (Wayland native, Ubuntu 26.04) | up266 | none (3) | no | 3 |
| gnome 50.1 (Wayland native, Ubuntu 26.04, no libdecor plugins) | rel264 | none (3) | no | 3 |
| gnome 50.1 (Wayland native, Ubuntu 26.04, no libdecor plugins) | up266 | none (3) | no | 3 |
| kwin 5.27.5 (X11) | rel264 | none (3) | no | 3 |
| kwin 5.27.5 (X11) | up266 | none (3) | no | 3 |
| kwin 6.8.4 (XWayland) | rel264 | none (3) | no | 3 |
| kwin 6.8.4 (XWayland) | up266 | none (3) | no | 3 |
| kwin 6.8.4 (Wayland native) | rel264 | none (3) | no | 3 |
| kwin 6.8.4 (Wayland native) | up266 | none (3) | no | 3 |
| marco 1.29.0 (X11) | rel264 | none (3) | no | 3 |
| marco 1.29.0 (X11) | up266 | none (3) | no | 3 |
| muffin 6.8.6 (X11) | rel264 | none (3) | no | 3 |
| muffin 6.8.6 (X11) | up266 | none (3) | no | 3 |
| mutter 43.8 (X11) | rel264 | none (3) | no | 3 |
| mutter 43.8 (X11) | up266 | none (3) | no | 3 |
| mutter 51.2 (XWayland) | rel264 | none (3) | no | 3 |
| mutter 51.2 (XWayland) | up266 | none (3) | no | 3 |
| mutter 51.2 (Wayland native, Arch) | rel264 | none (3) | no | 3 |
| mutter 51.2 (Wayland native, Arch) | up266 | none (3) | no | 3 |
| openbox 3.6.1 (X11) | rel264 | none (3) | no | 3 |
| openbox 3.6.1 (X11) | up266 | none (3) | no | 3 |
| openbox 3.6.1 (X11, Fedora 44) | rel264 | none (3) | no | 3 |
| openbox 3.6.1 (X11, Fedora 44) | up266 | none (3) | no | 3 |
| openbox 3.6.1 (X11, Ubuntu 26.04) | rel264 | none (3) | no | 3 |
| openbox 3.6.1 (X11, Ubuntu 26.04) | up266 | none (3) | no | 3 |
| sway 1.12 (XWayland) | rel264 | none (3) | no | 3 |
| sway 1.12 (XWayland) | up266 | none (3) | no | 3 |
| sway 1.12 (Wayland native) | rel264 | none (3) | no | 3 |
| sway 1.12 (Wayland native) | up266 | none (3) | no | 3 |
| weston 15.0.1 (XWayland) | rel264 | none (3) | no | 3 |
| weston 15.0.1 (XWayland) | up266 | none (3) | no | 3 |
| weston 15.0.1 (Wayland native) | rel264 | none (3) | no | 3 |
| weston 15.0.1 (Wayland native) | up266 | none (3) | no | 3 |
| xfwm4 4.20.0 (X11) | rel264 | none (3) | no | 3 |
| xfwm4 4.20.0 (X11) | up266 | none (3) | no | 3 |

## Coverage: `up266` v control `rel264`

| WM / compositor | where | session | screen | runs per build | has_frame | gets_focus | splash_centred | splash_has_no_title_bar | game_window_centred | title_menu_is_displayed | f12_toggle | note |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| gnome 50.1 (XWayland, Ubuntu 26.04) | docker | XWayland, Ubuntu 26.04 | 1920x1080 | rel264 3, up266 3 | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS | game window click failed in 1 of 3 runs, control in none of 3: rerun with more runs |
| gnome 50.1 (Wayland native, Ubuntu 26.04) | docker | Wayland native, Ubuntu 26.04 | 1920x1080 | rel264 3, up266 3 | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS |  |
| gnome 50.1 (Wayland native, Ubuntu 26.04, no libdecor plugins) | docker | Wayland native, Ubuntu 26.04, no libdecor plugins | 1920x1080 | rel264 3, up266 3 | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS |  |
| kwin 5.27.5 (X11) | docker | X11 | 1920x1080 | rel264 3, up266 3 | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS |  |
| kwin 6.8.4 (XWayland) | docker | XWayland | 1920x1080 | rel264 3, up266 3 | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS |  |
| kwin 6.8.4 (Wayland native) | docker | Wayland native | 1920x1080 | rel264 3, up266 3 | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS |  |
| kwin ? (XWayland) | docker | XWayland | - | rel264 0, up266 0 | NOT TESTED | NOT TESTED | NOT TESTED | NOT TESTED | NOT TESTED | NOT TESTED | NOT TESTED | not requested |
| marco 1.29.0 (X11) | docker | X11 | 1920x1080 | rel264 3, up266 3 | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS |  |
| muffin 6.8.6 (X11) | docker | X11 | 1920x1080 | rel264 3, up266 3 | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS |  |
| mutter 43.8 (X11) | docker | X11 | 1920x1080 | rel264 3, up266 3 | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS |  |
| mutter 51.2 (XWayland) | docker | XWayland | 1920x1080 | rel264 3, up266 3 | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS |  |
| mutter 51.2 (Wayland native, Arch) | docker | Wayland native, Arch | 1920x1080 | rel264 3, up266 3 | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS |  |
| openbox 3.6.1 (X11) | docker | X11 | 1920x1080 | rel264 3, up266 3 | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS |  |
| openbox 3.6.1 (X11, Fedora 44) | docker | X11, Fedora 44 | 1920x1080 | rel264 3, up266 3 | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS |  |
| openbox 3.6.1 (X11, Ubuntu 26.04) | docker | X11, Ubuntu 26.04 | 1920x1080 | rel264 3, up266 3 | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS |  |
| sway 1.12 (XWayland) | docker | XWayland | 1920x1080 | rel264 3, up266 3 | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS |  |
| sway 1.12 (Wayland native) | docker | Wayland native | 1920x1080 | rel264 3, up266 3 | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS |  |
| weston 15.0.1 (XWayland) | docker | XWayland | 1920x1080 | rel264 3, up266 3 | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS |  |
| weston 15.0.1 (Wayland native) | docker | Wayland native | 1920x1080 | rel264 3, up266 3 | NEEDS MORE RUNS | NEEDS MORE RUNS | NOT MEASURABLE | NEEDS MORE RUNS | NOT MEASURABLE | NEEDS MORE RUNS | NEEDS MORE RUNS |  |
| xfwm4 4.20.0 (X11) | docker | X11 | 1920x1080 | rel264 3, up266 3 | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS | NEEDS MORE RUNS |  |

## Environment

```
== rel264 (/mnt/Ext4Data/code/oolite/tools/oolite-ui-test-framework/results/overnight-20261209/rel264-vs-up266-rel264.raw)
date             2026-12-09T14:18Z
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
uitest_version   1.77.1a-3290-gc5c4f622b-dirty

purpose: Overnight 2026-12-09: the 1.93.1-264 release (libdecor-rs 0.1.2) against upstream 1.93.1-266 (libdecor-rs 0.1.3), every Docker desktop, 3 runs, every test with F12, at 1920x1080, with the fixed GNOME start (#128). The reference matrix for the #108 CI trial.
build rel264: Oolite-1.93.1-264-deployment-x86_64.AppImage

== up266 (/mnt/Ext4Data/code/oolite/tools/oolite-ui-test-framework/results/overnight-20261209/rel264-vs-up266-up266.raw)
date             2026-12-09T16:32Z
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
uitest_version   1.77.1a-3290-gc5c4f622b-dirty

purpose: Overnight 2026-12-09: the 1.93.1-264 release (libdecor-rs 0.1.2) against upstream 1.93.1-266 (libdecor-rs 0.1.3), every Docker desktop, 3 runs, every test with F12, at 1920x1080, with the fixed GNOME start (#128). The reference matrix for the #108 CI trial.
build up266: Oolite-1.93.1-266-deployment-x86_64.AppImage
```

Generated by uitest + verdict (python3 stdlib, deterministic). Centring tolerance 40 px, MINRUNS 10 (live desktop: 5). Rows: WM / compositor family A-Z, then version, then session; live desktop last.

## Runs with every measured criterion passing

A run counts only if all its measured criteria passed; unmeasured or skipped tests do not count as failures. Each cell is runs passed / runs measured, then PASS or FAIL.

| WM / compositor | screen | rel264 | up266 |
|---|---|---|---|
| gnome-wayland-native | 1920x1080 | 0/3 (FAIL) | 3/3 (PASS) |
| gnome-wayland-native-noplugins | 1920x1080 | 0/3 (FAIL) | 3/3 (PASS) |
| gnome-wayland-x11 | 1920x1080 | 3/3 (PASS) | 2/3 (FAIL) |
| kwin | 1920x1080 | 3/3 (PASS) | 3/3 (PASS) |
| kwin-native | 1920x1080 | 3/3 (PASS) | 3/3 (PASS) |
| kwin-xwayland | 1920x1080 | 3/3 (PASS) | 3/3 (PASS) |
| marco | 1920x1080 | 3/3 (PASS) | 3/3 (PASS) |
| muffin | 1920x1080 | 3/3 (PASS) | 3/3 (PASS) |
| mutter | 1920x1080 | 3/3 (PASS) | 3/3 (PASS) |
| mutter-native | 1920x1080 | 0/3 (FAIL) | 3/3 (PASS) |
| mutter-xwayland | 1920x1080 | 3/3 (PASS) | 3/3 (PASS) |
| openbox | 1920x1080 | 3/3 (PASS) | 3/3 (PASS) |
| openbox-fedora | 1920x1080 | 3/3 (PASS) | 3/3 (PASS) |
| openbox-ubuntu | 1920x1080 | 3/3 (PASS) | 3/3 (PASS) |
| sway-native | 1920x1080 | 3/3 (PASS) | 3/3 (PASS) |
| sway-xwayland | 1920x1080 | 3/3 (PASS) | 3/3 (PASS) |
| weston-native | 1920x1080 | 0/3 (FAIL) | 3/3 (PASS) |
| weston-xwayland | 1920x1080 | 3/3 (PASS) | 3/3 (PASS) |
| xfwm4 | 1920x1080 | 3/3 (PASS) | 3/3 (PASS) |

## What ran where

Each cell is runs passed / runs measured, then PASS or FAIL; – = not run, see the reasons below.

**rel264**

| environment | appimage_is_executable_file | environment_started | f12_toggle | f12_toggle_with_saved_window_larger_than_screen | fake_input_offered | game_launches | game_window_centred | gets_focus | has_frame | input_tool_present | key_repeat_off | observe_stage_agrees | render_device | saved_window_size_restored | screenshot_support | splash_centred | splash_has_no_title_bar | title_menu_is_displayed | title_menu_item_can_be_clicked | title_menu_responds_to_keys | window_fits_screen | window_size_as_requested |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| gnome 50.1 (XWayland, Ubuntu 26.04) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) |
| gnome 50.1 (Wayland native, Ubuntu 26.04) | 1/1 (PASS) | 1/1 (PASS) | 0/3 (FAIL) | 0/3 (FAIL) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 0/3 (FAIL) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) |
| gnome 50.1 (Wayland native, Ubuntu 26.04, no libdecor plugins) | 1/1 (PASS) | 1/1 (PASS) | 0/3 (FAIL) | 0/3 (FAIL) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 0/3 (FAIL) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) |
| kwin 5.27.5 (X11) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) |
| kwin 6.8.4 (XWayland) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) |
| kwin 6.8.4 (Wayland native) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) |
| marco 1.29.0 (X11) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) |
| muffin 6.8.6 (X11) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) |
| mutter 43.8 (X11) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) |
| mutter 51.2 (XWayland) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) |
| mutter 51.2 (Wayland native, Arch) | 1/1 (PASS) | 1/1 (PASS) | 0/3 (FAIL) | 0/3 (FAIL) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 0/3 (FAIL) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) |
| openbox 3.6.1 (X11) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) |
| openbox 3.6.1 (X11, Fedora 44) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) |
| openbox 3.6.1 (X11, Ubuntu 26.04) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) |
| sway 1.12 (XWayland) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) |
| sway 1.12 (Wayland native) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) |
| weston 15.0.1 (XWayland) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) |
| weston 15.0.1 (Wayland native) | 1/1 (PASS) | 1/1 (PASS) | 0/3 (FAIL) | 0/3 (FAIL) | 1/1 (PASS) | 3/3 (PASS) | – | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | – | 0/3 (FAIL) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) |
| xfwm4 4.20.0 (X11) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) |

**up266**

| environment | appimage_is_executable_file | environment_started | f12_toggle | f12_toggle_with_saved_window_larger_than_screen | fake_input_offered | game_launches | game_window_centred | gets_focus | has_frame | input_tool_present | key_repeat_off | observe_stage_agrees | render_device | saved_window_size_restored | screenshot_support | splash_centred | splash_has_no_title_bar | title_menu_is_displayed | title_menu_item_can_be_clicked | title_menu_responds_to_keys | window_fits_screen | window_size_as_requested |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| gnome 50.1 (XWayland, Ubuntu 26.04) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 2/3 (FAIL) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) |
| gnome 50.1 (Wayland native, Ubuntu 26.04) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) |
| gnome 50.1 (Wayland native, Ubuntu 26.04, no libdecor plugins) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) |
| kwin 5.27.5 (X11) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) |
| kwin 6.8.4 (XWayland) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) |
| kwin 6.8.4 (Wayland native) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) |
| marco 1.29.0 (X11) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) |
| muffin 6.8.6 (X11) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) |
| mutter 43.8 (X11) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) |
| mutter 51.2 (XWayland) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) |
| mutter 51.2 (Wayland native, Arch) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) |
| openbox 3.6.1 (X11) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) |
| openbox 3.6.1 (X11, Fedora 44) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) |
| openbox 3.6.1 (X11, Ubuntu 26.04) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) |
| sway 1.12 (XWayland) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) |
| sway 1.12 (Wayland native) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) |
| weston 15.0.1 (XWayland) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) |
| weston 15.0.1 (Wayland native) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | – | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | – | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) |
| xfwm4 4.20.0 (X11) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 1/1 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) | 3/3 (PASS) |

**Not run, and why:**

- NOT APPLICABLE: window position is not a supported feature here. On native Wayland a client cannot position its own window, and weston-native places every new window at random; Oolite saves only its window size, never its position: game_window_centred (weston-native); splash_centred (weston-native)

## What cannot be tested where

Tests an environment cannot measure, from this run's skip reasons (NOT TESTED, a choice of the run, is not listed). A limit that is fixed drops off this table by itself. See LESSONS.md and the issues for each.

| test | weston 15.0.1 (Wayland native) | measured in |
|---|---|---|
| game_window_centred | L1 | 18 of 19 environments |
| splash_centred | L1 | 18 of 19 environments |

- **L1** NOT APPLICABLE: window position is not a supported feature here. On native Wayland a client cannot position its own window, and this environment places every new window at random; Oolite saves only its window size, never its position

## Outcomes (control `rel264` v candidate, per cell)
- **WORKS** tested, both pass every criterion. **FIXED** control fails, candidate passes (significant). **STILL BROKEN** both fail the same criterion. **REGRESSED** control passes, candidate fails (significant).
- **SUSPECT** candidate fails where control passes, too few runs to be sure. **NEEDS MORE RUNS** nothing failed but fewer than MINRUNS runs (or too few to be significant). **NOT MEASURABLE** this criterion cannot be observed here (NA). **NOT TESTED** the environment was not run (reason given).
- NA / not tested is never a failure. One-sided exact Fisher test, alpha 0.05. Exit code 1 only if a candidate (up266) is REGRESSED.


## Results per cell and criterion

| WM / compositor | where | session | screen | build | outcome | detail |
|---|---|---|---|---|---|---|
| gnome 50.1 (XWayland, Ubuntu 26.04) | docker | XWayland, Ubuntu 26.04 | 1920x1080 | up266 | SUSPECT | game window click failed in 1 of 3 runs, control in none of 3: rerun with more runs |
| gnome 50.1 (Wayland native, Ubuntu 26.04) | docker | Wayland native, Ubuntu 26.04 | 1920x1080 | up266 | NEEDS MORE RUNS | frame tested 3 runs, all passed, below 10 needed; focus tested 3 runs, all passed, below 10 needed; splash_centred tested 3 runs, all passed, below 10 needed; splash_bare control failed in 3 of 3 runs, candidate in none of 3, but too few runs for significance; centred tested 3 runs, all passed, below 10 needed; renders tested 3 runs, all passed, below 10 needed; toggle frame tested 3 runs, all passed, below 10 needed; toggle focus tested 3 runs, all passed, below 10 needed; toggle centred tested 3 runs, all passed, below 10 needed; prereqs tested 3 runs, all passed, below 10 needed; launch tested 3 runs, all passed, below 10 needed; game window size tested 3 runs, all passed, below 10 needed; game window keys tested 3 runs, all passed, below 10 needed; game window click tested 3 runs, all passed, below 10 needed; game window F12 big control failed in 3 of 3 runs, candidate in none of 3, but too few runs for significance |
| gnome 50.1 (Wayland native, Ubuntu 26.04, no libdecor plugins) | docker | Wayland native, Ubuntu 26.04, no libdecor plugins | 1920x1080 | up266 | NEEDS MORE RUNS | frame tested 3 runs, all passed, below 10 needed; focus tested 3 runs, all passed, below 10 needed; splash_centred tested 3 runs, all passed, below 10 needed; splash_bare control failed in 3 of 3 runs, candidate in none of 3, but too few runs for significance; centred tested 3 runs, all passed, below 10 needed; renders tested 3 runs, all passed, below 10 needed; toggle frame tested 3 runs, all passed, below 10 needed; toggle focus tested 3 runs, all passed, below 10 needed; toggle centred tested 3 runs, all passed, below 10 needed; prereqs tested 3 runs, all passed, below 10 needed; launch tested 3 runs, all passed, below 10 needed; game window size tested 3 runs, all passed, below 10 needed; game window keys tested 3 runs, all passed, below 10 needed; game window click tested 3 runs, all passed, below 10 needed; game window F12 big control failed in 3 of 3 runs, candidate in none of 3, but too few runs for significance |
| kwin 5.27.5 (X11) | docker | X11 | 1920x1080 | up266 | NEEDS MORE RUNS | frame tested 3 runs, all passed, below 10 needed; focus tested 3 runs, all passed, below 10 needed; splash_centred tested 3 runs, all passed, below 10 needed; splash_bare tested 3 runs, all passed, below 10 needed; centred tested 3 runs, all passed, below 10 needed; renders tested 3 runs, all passed, below 10 needed; toggle frame tested 3 runs, all passed, below 10 needed; toggle focus tested 3 runs, all passed, below 10 needed; toggle centred tested 3 runs, all passed, below 10 needed; prereqs tested 3 runs, all passed, below 10 needed; launch tested 3 runs, all passed, below 10 needed; game window size tested 3 runs, all passed, below 10 needed; game window keys tested 3 runs, all passed, below 10 needed; game window click tested 3 runs, all passed, below 10 needed; game window F12 big tested 3 runs, all passed, below 10 needed |
| kwin 6.8.4 (XWayland) | docker | XWayland | 1920x1080 | up266 | NEEDS MORE RUNS | frame tested 3 runs, all passed, below 10 needed; focus tested 3 runs, all passed, below 10 needed; splash_centred tested 3 runs, all passed, below 10 needed; splash_bare tested 3 runs, all passed, below 10 needed; centred tested 3 runs, all passed, below 10 needed; renders tested 3 runs, all passed, below 10 needed; toggle frame tested 3 runs, all passed, below 10 needed; toggle focus tested 3 runs, all passed, below 10 needed; toggle centred tested 3 runs, all passed, below 10 needed; prereqs tested 3 runs, all passed, below 10 needed; launch tested 3 runs, all passed, below 10 needed; game window size tested 3 runs, all passed, below 10 needed; game window keys tested 3 runs, all passed, below 10 needed; game window click tested 3 runs, all passed, below 10 needed; game window F12 big tested 3 runs, all passed, below 10 needed |
| kwin 6.8.4 (Wayland native) | docker | Wayland native | 1920x1080 | up266 | NEEDS MORE RUNS | frame tested 3 runs, all passed, below 10 needed; focus tested 3 runs, all passed, below 10 needed; splash_centred tested 3 runs, all passed, below 10 needed; splash_bare tested 3 runs, all passed, below 10 needed; centred tested 3 runs, all passed, below 10 needed; renders tested 3 runs, all passed, below 10 needed; toggle frame tested 3 runs, all passed, below 10 needed; toggle focus tested 3 runs, all passed, below 10 needed; toggle centred tested 3 runs, all passed, below 10 needed; prereqs tested 3 runs, all passed, below 10 needed; launch tested 3 runs, all passed, below 10 needed; game window size tested 3 runs, all passed, below 10 needed; game window keys tested 3 runs, all passed, below 10 needed; game window click tested 3 runs, all passed, below 10 needed; game window F12 big tested 3 runs, all passed, below 10 needed |
| kwin ? (XWayland) | docker | XWayland | - | up266 | NOT TESTED | not requested |
| marco 1.29.0 (X11) | docker | X11 | 1920x1080 | up266 | NEEDS MORE RUNS | frame tested 3 runs, all passed, below 10 needed; focus tested 3 runs, all passed, below 10 needed; splash_centred tested 3 runs, all passed, below 10 needed; splash_bare tested 3 runs, all passed, below 10 needed; centred tested 3 runs, all passed, below 10 needed; renders tested 3 runs, all passed, below 10 needed; toggle frame tested 3 runs, all passed, below 10 needed; toggle focus tested 3 runs, all passed, below 10 needed; toggle centred tested 3 runs, all passed, below 10 needed; prereqs tested 3 runs, all passed, below 10 needed; launch tested 3 runs, all passed, below 10 needed; game window size tested 3 runs, all passed, below 10 needed; game window keys tested 3 runs, all passed, below 10 needed; game window click tested 3 runs, all passed, below 10 needed; game window F12 big tested 3 runs, all passed, below 10 needed |
| muffin 6.8.6 (X11) | docker | X11 | 1920x1080 | up266 | NEEDS MORE RUNS | frame tested 3 runs, all passed, below 10 needed; focus tested 3 runs, all passed, below 10 needed; splash_centred tested 3 runs, all passed, below 10 needed; splash_bare tested 3 runs, all passed, below 10 needed; centred tested 3 runs, all passed, below 10 needed; renders tested 3 runs, all passed, below 10 needed; toggle frame tested 3 runs, all passed, below 10 needed; toggle focus tested 3 runs, all passed, below 10 needed; toggle centred tested 3 runs, all passed, below 10 needed; prereqs tested 3 runs, all passed, below 10 needed; launch tested 3 runs, all passed, below 10 needed; game window size tested 3 runs, all passed, below 10 needed; game window keys tested 3 runs, all passed, below 10 needed; game window click tested 3 runs, all passed, below 10 needed; game window F12 big tested 3 runs, all passed, below 10 needed |
| mutter 43.8 (X11) | docker | X11 | 1920x1080 | up266 | NEEDS MORE RUNS | frame tested 3 runs, all passed, below 10 needed; focus tested 3 runs, all passed, below 10 needed; splash_centred tested 3 runs, all passed, below 10 needed; splash_bare tested 3 runs, all passed, below 10 needed; centred tested 3 runs, all passed, below 10 needed; renders tested 3 runs, all passed, below 10 needed; toggle frame tested 3 runs, all passed, below 10 needed; toggle focus tested 3 runs, all passed, below 10 needed; toggle centred tested 3 runs, all passed, below 10 needed; prereqs tested 3 runs, all passed, below 10 needed; launch tested 3 runs, all passed, below 10 needed; game window size tested 3 runs, all passed, below 10 needed; game window keys tested 3 runs, all passed, below 10 needed; game window click tested 3 runs, all passed, below 10 needed; game window F12 big tested 3 runs, all passed, below 10 needed |
| mutter 51.2 (XWayland) | docker | XWayland | 1920x1080 | up266 | NEEDS MORE RUNS | frame tested 3 runs, all passed, below 10 needed; focus tested 3 runs, all passed, below 10 needed; splash_centred tested 3 runs, all passed, below 10 needed; splash_bare tested 3 runs, all passed, below 10 needed; centred tested 3 runs, all passed, below 10 needed; renders tested 3 runs, all passed, below 10 needed; toggle frame tested 3 runs, all passed, below 10 needed; toggle focus tested 3 runs, all passed, below 10 needed; toggle centred tested 3 runs, all passed, below 10 needed; prereqs tested 3 runs, all passed, below 10 needed; launch tested 3 runs, all passed, below 10 needed; game window size tested 3 runs, all passed, below 10 needed; game window keys tested 3 runs, all passed, below 10 needed; game window click tested 3 runs, all passed, below 10 needed; game window F12 big tested 3 runs, all passed, below 10 needed |
| mutter 51.2 (Wayland native, Arch) | docker | Wayland native, Arch | 1920x1080 | up266 | NEEDS MORE RUNS | frame tested 3 runs, all passed, below 10 needed; focus tested 3 runs, all passed, below 10 needed; splash_centred tested 3 runs, all passed, below 10 needed; splash_bare control failed in 3 of 3 runs, candidate in none of 3, but too few runs for significance; centred tested 3 runs, all passed, below 10 needed; renders tested 3 runs, all passed, below 10 needed; toggle frame tested 3 runs, all passed, below 10 needed; toggle focus tested 3 runs, all passed, below 10 needed; toggle centred tested 3 runs, all passed, below 10 needed; prereqs tested 3 runs, all passed, below 10 needed; launch tested 3 runs, all passed, below 10 needed; game window size tested 3 runs, all passed, below 10 needed; game window keys tested 3 runs, all passed, below 10 needed; game window click tested 3 runs, all passed, below 10 needed; game window F12 big control failed in 3 of 3 runs, candidate in none of 3, but too few runs for significance |
| openbox 3.6.1 (X11) | docker | X11 | 1920x1080 | up266 | NEEDS MORE RUNS | frame tested 3 runs, all passed, below 10 needed; focus tested 3 runs, all passed, below 10 needed; splash_centred tested 3 runs, all passed, below 10 needed; splash_bare tested 3 runs, all passed, below 10 needed; centred tested 3 runs, all passed, below 10 needed; renders tested 3 runs, all passed, below 10 needed; toggle frame tested 3 runs, all passed, below 10 needed; toggle focus tested 3 runs, all passed, below 10 needed; toggle centred tested 3 runs, all passed, below 10 needed; prereqs tested 3 runs, all passed, below 10 needed; launch tested 3 runs, all passed, below 10 needed; game window size tested 3 runs, all passed, below 10 needed; game window keys tested 3 runs, all passed, below 10 needed; game window click tested 3 runs, all passed, below 10 needed; game window F12 big tested 3 runs, all passed, below 10 needed |
| openbox 3.6.1 (X11, Fedora 44) | docker | X11, Fedora 44 | 1920x1080 | up266 | NEEDS MORE RUNS | frame tested 3 runs, all passed, below 10 needed; focus tested 3 runs, all passed, below 10 needed; splash_centred tested 3 runs, all passed, below 10 needed; splash_bare tested 3 runs, all passed, below 10 needed; centred tested 3 runs, all passed, below 10 needed; renders tested 3 runs, all passed, below 10 needed; toggle frame tested 3 runs, all passed, below 10 needed; toggle focus tested 3 runs, all passed, below 10 needed; toggle centred tested 3 runs, all passed, below 10 needed; prereqs tested 3 runs, all passed, below 10 needed; launch tested 3 runs, all passed, below 10 needed; game window size tested 3 runs, all passed, below 10 needed; game window keys tested 3 runs, all passed, below 10 needed; game window click tested 3 runs, all passed, below 10 needed; game window F12 big tested 3 runs, all passed, below 10 needed |
| openbox 3.6.1 (X11, Ubuntu 26.04) | docker | X11, Ubuntu 26.04 | 1920x1080 | up266 | NEEDS MORE RUNS | frame tested 3 runs, all passed, below 10 needed; focus tested 3 runs, all passed, below 10 needed; splash_centred tested 3 runs, all passed, below 10 needed; splash_bare tested 3 runs, all passed, below 10 needed; centred tested 3 runs, all passed, below 10 needed; renders tested 3 runs, all passed, below 10 needed; toggle frame tested 3 runs, all passed, below 10 needed; toggle focus tested 3 runs, all passed, below 10 needed; toggle centred tested 3 runs, all passed, below 10 needed; prereqs tested 3 runs, all passed, below 10 needed; launch tested 3 runs, all passed, below 10 needed; game window size tested 3 runs, all passed, below 10 needed; game window keys tested 3 runs, all passed, below 10 needed; game window click tested 3 runs, all passed, below 10 needed; game window F12 big tested 3 runs, all passed, below 10 needed |
| sway 1.12 (XWayland) | docker | XWayland | 1920x1080 | up266 | NEEDS MORE RUNS | frame tested 3 runs, all passed, below 10 needed; focus tested 3 runs, all passed, below 10 needed; splash_centred tested 3 runs, all passed, below 10 needed; splash_bare tested 3 runs, all passed, below 10 needed; centred tested 3 runs, all passed, below 10 needed; renders tested 3 runs, all passed, below 10 needed; toggle frame tested 3 runs, all passed, below 10 needed; toggle focus tested 3 runs, all passed, below 10 needed; toggle centred tested 3 runs, all passed, below 10 needed; prereqs tested 3 runs, all passed, below 10 needed; launch tested 3 runs, all passed, below 10 needed; game window size tested 3 runs, all passed, below 10 needed; game window keys tested 3 runs, all passed, below 10 needed; game window click tested 3 runs, all passed, below 10 needed; game window F12 big tested 3 runs, all passed, below 10 needed |
| sway 1.12 (Wayland native) | docker | Wayland native | 1920x1080 | up266 | NEEDS MORE RUNS | frame tested 3 runs, all passed, below 10 needed; focus tested 3 runs, all passed, below 10 needed; splash_centred tested 3 runs, all passed, below 10 needed; splash_bare tested 3 runs, all passed, below 10 needed; centred tested 3 runs, all passed, below 10 needed; renders tested 3 runs, all passed, below 10 needed; toggle frame tested 3 runs, all passed, below 10 needed; toggle focus tested 3 runs, all passed, below 10 needed; toggle centred tested 3 runs, all passed, below 10 needed; prereqs tested 3 runs, all passed, below 10 needed; launch tested 3 runs, all passed, below 10 needed; game window size tested 3 runs, all passed, below 10 needed; game window keys tested 3 runs, all passed, below 10 needed; game window click tested 3 runs, all passed, below 10 needed; game window F12 big tested 3 runs, all passed, below 10 needed |
| weston 15.0.1 (XWayland) | docker | XWayland | 1920x1080 | up266 | NEEDS MORE RUNS | frame tested 3 runs, all passed, below 10 needed; focus tested 3 runs, all passed, below 10 needed; splash_centred tested 3 runs, all passed, below 10 needed; splash_bare tested 3 runs, all passed, below 10 needed; centred tested 3 runs, all passed, below 10 needed; renders tested 3 runs, all passed, below 10 needed; toggle frame tested 3 runs, all passed, below 10 needed; toggle focus tested 3 runs, all passed, below 10 needed; toggle centred tested 3 runs, all passed, below 10 needed; prereqs tested 3 runs, all passed, below 10 needed; launch tested 3 runs, all passed, below 10 needed; game window size tested 3 runs, all passed, below 10 needed; game window keys tested 3 runs, all passed, below 10 needed; game window click tested 3 runs, all passed, below 10 needed; game window F12 big tested 3 runs, all passed, below 10 needed |
| weston 15.0.1 (Wayland native) | docker | Wayland native | 1920x1080 | up266 | NEEDS MORE RUNS | frame tested 3 runs, all passed, below 10 needed; focus tested 3 runs, all passed, below 10 needed; splash_bare control failed in 3 of 3 runs, candidate in none of 3, but too few runs for significance; renders tested 3 runs, all passed, below 10 needed; toggle frame tested 3 runs, all passed, below 10 needed; toggle focus tested 3 runs, all passed, below 10 needed; prereqs tested 3 runs, all passed, below 10 needed; launch tested 3 runs, all passed, below 10 needed; game window size tested 3 runs, all passed, below 10 needed; game window keys tested 3 runs, all passed, below 10 needed; game window click tested 3 runs, all passed, below 10 needed; game window F12 big control failed in 3 of 3 runs, candidate in none of 3, but too few runs for significance |
| xfwm4 4.20.0 (X11) | docker | X11 | 1920x1080 | up266 | NEEDS MORE RUNS | frame tested 3 runs, all passed, below 10 needed; focus tested 3 runs, all passed, below 10 needed; splash_centred tested 3 runs, all passed, below 10 needed; splash_bare tested 3 runs, all passed, below 10 needed; centred tested 3 runs, all passed, below 10 needed; renders tested 3 runs, all passed, below 10 needed; toggle frame tested 3 runs, all passed, below 10 needed; toggle focus tested 3 runs, all passed, below 10 needed; toggle centred tested 3 runs, all passed, below 10 needed; prereqs tested 3 runs, all passed, below 10 needed; launch tested 3 runs, all passed, below 10 needed; game window size tested 3 runs, all passed, below 10 needed; game window keys tested 3 runs, all passed, below 10 needed; game window click tested 3 runs, all passed, below 10 needed; game window F12 big tested 3 runs, all passed, below 10 needed |

## Machine-readable outcomes

```
gnome 50.1 (XWayland, Ubuntu 26.04) | docker | XWayland, Ubuntu 26.04 | 1920x1080 | up266 = SUSPECT
gnome 50.1 (Wayland native, Ubuntu 26.04) | docker | Wayland native, Ubuntu 26.04 | 1920x1080 | up266 = NEEDS MORE RUNS
gnome 50.1 (Wayland native, Ubuntu 26.04, no libdecor plugins) | docker | Wayland native, Ubuntu 26.04, no libdecor plugins | 1920x1080 | up266 = NEEDS MORE RUNS
kwin 5.27.5 (X11) | docker | X11 | 1920x1080 | up266 = NEEDS MORE RUNS
kwin 6.8.4 (XWayland) | docker | XWayland | 1920x1080 | up266 = NEEDS MORE RUNS
kwin 6.8.4 (Wayland native) | docker | Wayland native | 1920x1080 | up266 = NEEDS MORE RUNS
kwin ? (XWayland) | docker | XWayland | - | up266 = NOT TESTED
marco 1.29.0 (X11) | docker | X11 | 1920x1080 | up266 = NEEDS MORE RUNS
muffin 6.8.6 (X11) | docker | X11 | 1920x1080 | up266 = NEEDS MORE RUNS
mutter 43.8 (X11) | docker | X11 | 1920x1080 | up266 = NEEDS MORE RUNS
mutter 51.2 (XWayland) | docker | XWayland | 1920x1080 | up266 = NEEDS MORE RUNS
mutter 51.2 (Wayland native, Arch) | docker | Wayland native, Arch | 1920x1080 | up266 = NEEDS MORE RUNS
openbox 3.6.1 (X11) | docker | X11 | 1920x1080 | up266 = NEEDS MORE RUNS
openbox 3.6.1 (X11, Fedora 44) | docker | X11, Fedora 44 | 1920x1080 | up266 = NEEDS MORE RUNS
openbox 3.6.1 (X11, Ubuntu 26.04) | docker | X11, Ubuntu 26.04 | 1920x1080 | up266 = NEEDS MORE RUNS
sway 1.12 (XWayland) | docker | XWayland | 1920x1080 | up266 = NEEDS MORE RUNS
sway 1.12 (Wayland native) | docker | Wayland native | 1920x1080 | up266 = NEEDS MORE RUNS
weston 15.0.1 (XWayland) | docker | XWayland | 1920x1080 | up266 = NEEDS MORE RUNS
weston 15.0.1 (Wayland native) | docker | Wayland native | 1920x1080 | up266 = NEEDS MORE RUNS
xfwm4 4.20.0 (X11) | docker | X11 | 1920x1080 | up266 = NEEDS MORE RUNS
```

Candidates REGRESSED: 0
