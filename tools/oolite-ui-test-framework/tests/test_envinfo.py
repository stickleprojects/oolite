"""Host mode's live-desktop detection (envinfo.detect_host): the [families.*] tables in environments.toml say which names identify each
window manager and how to read its version (#121). No desktop: the X window manager's name and the version commands are faked."""
import pytest

from oolite_ui_test_framework import envinfo, registry

ENVS = registry.load()[0]


def detect(monkeypatch, session, desktop, x_wm="", installed=(), out="", ran=None):
    monkeypatch.setenv("XDG_SESSION_TYPE", session); monkeypatch.setenv("XDG_CURRENT_DESKTOP", desktop)
    monkeypatch.setattr(envinfo, "x_wm_name", lambda: x_wm)
    monkeypatch.setattr(envinfo.shutil, "which", lambda t: "/usr/bin/" + t if t in installed else None)
    def run(cmd, timeout=5):
        if ran is not None: ran.append(cmd)
        return out
    monkeypatch.setattr(envinfo, "_run", run)
    return envinfo.detect_host(ENVS)


@pytest.mark.parametrize("session, desktop, x_wm, binary, wm", [
    ("wayland", "KDE", "", "kwin_wayland", "kwin"),             # Plasma on Wayland: no X window manager to read until XWayland starts
    ("wayland", "KDE", "KWin", "kwin_wayland", "kwin"),
    ("x11", "KDE", "KWin", "kwin_x11", "kwin"),                 # an X11 session: the version command of the family's X11 environment
    ("x11", "MATE", "Metacity (Marco)", "marco", "marco"),
    ("x11", "XFCE", "Xfwm4", "xfwm4", "xfwm4"),
    ("x11", "X-Cinnamon", "Mutter (Muffin)", "muffin", "muffin"),
    ("wayland", "sway", "", "sway", "sway"),
    ("wayland", "ubuntu:GNOME", "GNOME Shell", "gnome-shell", "gnome"),
    ("x11", "GNOME", "GNOME Shell", "gnome-shell", "gnome"),       # no X11 environment in the family: the family's own version command
    ("x11", "", "Openbox", "openbox", "openbox"),
])
def test_the_family_whose_names_match_is_the_desktop_and_its_version_command_runs(monkeypatch, session, desktop, x_wm, binary, wm):
    ran = []
    h = detect(monkeypatch, session, desktop, x_wm, installed=(binary,), out="version 6.5.4\n", ran=ran)
    assert (h["wm"], h["version"], h["session"]) == (wm, "6.5.4", session)
    assert ran == [[binary, "--version"]]


def test_an_unknown_desktop_is_reported_by_its_window_managers_own_name(monkeypatch):
    h = detect(monkeypatch, "x11", "LXQt", "Fluxbox Window Manager")
    assert (h["wm"], h["version"], h["desktop"]) == ("Fluxbox_Window_Manager", "unknown", "LXQt")


def test_a_matching_desktop_without_its_version_command_installed_has_version_unknown(monkeypatch):
    ran = []
    h = detect(monkeypatch, "x11", "", "Openbox", installed=(), ran=ran)
    assert (h["wm"], h["version"], ran) == ("openbox", "unknown", [])
