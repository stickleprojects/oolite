# Terms used in these guides

The guides in this folder use these words with these meanings.

| Term | Meaning |
|---|---|
| **backend** | the part that finds the game window and takes screenshots of it. |
| **compositor** | the Wayland equivalent of a window manager; it also draws the screen (sway, weston, GNOME's mutter). |
| **environment** | one desktop the tests run in, such as openbox on Fedora. Each one is an `[env.<name>]` table in `environments.toml` and a row in the report's desktop matrix. |
| **family** | one window manager or compositor, whichever session or image it runs in: the three openbox environments are one family. Each one is a `[families.<name>]` table in `environments.toml`, which gives the name the report shows, how host mode recognises it, and the command that prints its version. |
| **headless** | runs without a monitor; every environment in Docker is headless. |
| **image** | the Docker image an environment runs in: a Linux distribution with an X server or compositor, the window manager and the test tools. Each one is an `[images.<name>]` table and a Dockerfile in `docker/`. |
| **IPC** | a compositor's own command interface for other programs, such as `swaymsg`. |
| **key injector** | a small program that sends key presses and mouse clicks to the game as if a person made them. |
| **native Wayland session** | the game talks to the compositor directly, with no X server in between. This is where the libdecor bugs show. |
| **not measurable (❓)** | the test tools cannot see that check in this environment: a gap in the tools, not a bug in the game. |
| **OCR** | reading text from a screenshot; the screen tests use it to read the game's menus. |
| **openbox** | a small, plain X11 window manager. Every test image has it, so the guides use it as the common reference: an openbox row on one image compares directly with an openbox row on another. |
| **precondition tests** | the first tests in each environment. They check that the desktop came up and the test tools work, before any game check counts. |
| **probe** | the part of the framework that looks at the game window from outside: where it is, whether it has a title bar, focus or full screen. It reports an `Obs` (observation). |
| **protocol** | in Wayland, a named set of messages a compositor may offer, such as `zwp_virtual_keyboard_v1` for fake keyboards. `wayland-info` lists the ones a compositor offers. |
| **stage** | a full distribution desktop, such as GNOME on Ubuntu, started by the scripts in `stages/`; see [stages/README.md](../../stages/README.md). |
| **window manager** | the program that draws title bars and decides where windows go on an X11 desktop (openbox, KWin, IceWM). |
| **wlroots** | a library many Wayland compositors are built on, such as sway and labwc. Compositors built on it usually offer the same extra protocols, so one tool often works on all of them. |
| **X11 session** | the game talks to an X server, as on a traditional Linux desktop. |
| **XTEST** | the X11 feature for sending fake key presses and clicks; `xdotool` uses it. It does not reach native Wayland programs. |
| **Xvfb** | an X server that draws into memory instead of onto a monitor, so the tests need no screen. |
| **XWayland** | an X server that runs inside a Wayland compositor, so X11 programs work there. "The XWayland session" means the game running as an X11 program on a Wayland desktop. |
