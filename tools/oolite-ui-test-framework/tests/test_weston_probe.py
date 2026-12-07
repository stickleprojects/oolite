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
    assert o.mon == (0, 0, 1920, 1080) and o.focused is None and o.fullscreen is None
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
