"""The weston probe (#45): `weston-debug scene-graph` dumps recorded from weston 15.0.1 headless with the 1.93.1-264 AppImage as a
native Wayland client (libdecor-rs draws a title bar on both the splash and the game window)."""
import os

from oolite_ui_test_framework import scenarios, window_probes

FIX = os.path.join(os.path.dirname(__file__), "fixtures")


def dump(name):
    with open(os.path.join(FIX, "weston-scene-graph-%s.txt" % name)) as f: return f.read()


def test_splash_with_libdecor_title_bar():
    o = window_probes.parse_weston_scene(dump("splash"))
    assert o.client == (487, 78, 768, 768) and o.win == 26 and o.framed == 1
    assert o.outer == (483, 42, 776, 808)               # title bar (32 px) and 4 px borders; the enclosing grip surface left out
    assert o.mon == (0, 0, 1920, 1080) and o.focused is None and o.fullscreen == 0 and o.pid is not None
    assert scenarios.decorated(o) == 1                  # 36 px above the content, 4 below: a title bar


def test_game_window_is_a_new_surface():
    o = window_probes.parse_weston_scene(dump("game"))
    assert o.client == (617, 219, 1280, 720) and o.win == 30 and o.framed == 1


def test_no_game_window_yet():
    assert window_probes.parse_weston_scene(dump("empty")) is None
    assert window_probes.parse_weston_scene("") is None


def test_probe_runs_weston_debug_and_survives_garbage():
    calls = []
    p = window_probes.WestonProbe({}, run=lambda cmd: calls.append(cmd) or dump("splash"))
    assert p.observe().win == 26 and calls == [["weston-debug", "scene-graph"]]
    assert window_probes.WestonProbe({}, run=lambda cmd: "weston-debug: no such scope").observe().outer is None
    assert window_probes.make_probe("weston").name == "weston"


def test_full_screen_is_the_fullscreen_layer():
    """desktop-shell keeps full-screen windows in layer 0xb0000000 and the rest in 0x50000000 (#53). The fixture's game window is in
    the normal layer; moved to the fullscreen layer it is full screen. A dump without layer lines says nothing."""
    text = dump("game")
    assert window_probes.parse_weston_scene(text).fullscreen == 0
    lines = text.splitlines(); i = next(n for n, l in enumerate(lines) if "role xdg_toplevel" in l)
    j = next(n for n, l in enumerate(lines) if l.startswith("Layer 3 (pos 0xb0000000)"))
    moved = lines[:j + 1] + lines[i:] + lines[j + 1:i]   # the game's views (and all after) now come right after the fullscreen layer line
    o = window_probes.parse_weston_scene("\n".join(moved))
    assert o.fullscreen == 1 and o.client == (617, 219, 1280, 720)
    assert window_probes.parse_weston_scene("\n".join(l for l in lines if not l.startswith("Layer"))).fullscreen is None


KEYBOARD_LOG = """\
[2026-12-07 20:36:57.352][proto] client 0x59ccc8589b40 (PID 56) ev wl_keyboard@17.enter(5, wl_surface@26, array)
[2026-12-07 20:36:59.100][proto] client 0x59ccc8589b40 (PID 56) ev wl_keyboard@17.leave(6, wl_surface@26)
[2026-12-07 20:36:59.200][proto] client 0x59ccc8589b40 (PID 56) ev wl_keyboard@17.enter(7, wl_surface@30, array)
"""


def test_keyboard_focus_from_the_protocol_log():
    """The last wl_keyboard enter not followed by its leave (#53); the surface number is the scene graph's surface ID."""
    assert window_probes.weston_keyboard_focus(KEYBOARD_LOG) == (56, 30)
    assert window_probes.weston_keyboard_focus("\n".join(KEYBOARD_LOG.splitlines()[:2])) is None
    assert window_probes.weston_keyboard_focus("") is None
    other = KEYBOARD_LOG + "[..][proto] client 0x1 (PID 77) ev wl_keyboard@3.enter(8, wl_surface@14, array)\n"
    assert window_probes.weston_keyboard_focus(other) == (77, 14)


def test_probe_reports_focus_when_the_game_window_has_the_keyboard(tmp_path):
    log = tmp_path / "kb.log"
    game = window_probes.parse_weston_scene(dump("game"))
    log.write_text(KEYBOARD_LOG.replace("PID 56", "PID %d" % game.pid))
    p = window_probes.WestonProbe({}, run=lambda cmd: dump("game"), keyboard_log=str(log))
    assert p.observe().focused == 1
    log.write_text(KEYBOARD_LOG.replace("PID 56", "PID %d" % (game.pid + 1)))   # another client has the keyboard
    assert p.observe().focused == 0
    assert window_probes.WestonProbe({}, run=lambda cmd: dump("game"), keyboard_log=str(tmp_path / "missing")).observe().focused == 0
    assert window_probes.WestonProbe({}, run=lambda cmd: dump("game")).observe().focused is None   # no VNC seat: no keyboard at all
    env = {"UITEST_WESTON_KEYBOARD_LOG": str(log)}
    assert window_probes.WestonProbe(env, run=lambda cmd: dump("game")).keyboard_log == str(log)


def test_weston_backend_grabs_the_window_from_the_vnc_screenshot(tmp_path):
    from PIL import Image
    path = str(tmp_path / "shot.png"); sent = []
    def send(cmd):
        sent.append(cmd); im = Image.new("RGB", (1920, 1080), (0, 0, 0)); im.paste((200, 100, 50), (617, 219, 617 + 1280, 219 + 720)); im.save(path)
    probe = window_probes.WestonProbe({}, run=lambda cmd: dump("game"))
    b = window_probes.WestonBackend(probe, capture=lambda box, env: window_probes.vnc_capture(box, env, send=send, path=path))
    assert b.find_window() == 1 and b.abs_geom(1) == (617, 219, 1280, 720)
    w, h, data = b.grab(1)
    assert (w, h) == (1280, 720) and data[:3] == bytes([200, 100, 50]) and data[-3:] == bytes([200, 100, 50])
    assert sent == ["shot %s" % path]
    def fails(cmd): raise RuntimeError("uitest-vncinput: 'shot' -> 'error: the VNC server closed the connection'")
    assert window_probes.vnc_capture((0, 0, 10, 10), send=fails, path=path) is None


def test_session_connects_the_one_vnc_seat_and_logs_keyboard_focus(monkeypatch, tmp_path):
    """keys = vnc: the injector connects once, before the game (a second client's seat going away takes weston down), and the protocol
    log's keyboard lines go where the weston probe reads them (#53). A failed login is a SessionError naming weston's log."""
    import types
    from oolite_ui_test_framework import fakeinput, session as sessmod
    sent = []; popened = []
    monkeypatch.setattr(fakeinput, "select", lambda mode: sent.append(("select", mode)))
    monkeypatch.setattr(fakeinput, "send", lambda cmd: sent.append(("send", cmd)))
    monkeypatch.delenv("UITEST_WESTON_KEYBOARD_LOG", raising=False)
    s = sessmod.Session(types.SimpleNamespace(name="weston-native", kind="wayland", keys="vnc"), log_dir=str(tmp_path))
    monkeypatch.setattr(s, "_popen", lambda cmd, log: popened.append((cmd, log)))
    s._connect_vnc_seat(); s._weston_keyboard_log()
    assert sent == [("select", "vnc"), ("send", "ping")]
    assert popened[0][0].startswith("weston-debug proto | grep") and "wl_keyboard" in popened[0][0] and popened[0][1] == "weston-keyboard.log"
    assert os.environ["UITEST_WESTON_KEYBOARD_LOG"] == str(tmp_path / "weston-keyboard.log")
    def refused(cmd): raise RuntimeError("uitest-vncinput: 'ping' -> \"error: weston's VNC seat cannot be reached\"")
    monkeypatch.setattr(fakeinput, "send", refused)
    import pytest
    with pytest.raises(sessmod.SessionError, match="cannot connect to weston's VNC backend"): s._connect_vnc_seat()
