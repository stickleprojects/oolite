"""`python -m oolite_ui_test_framework.probes observe` (probes/__main__.py) and the thin observe.sh scripts that call it, so every
desktop has an observe stage that sees what the tests see (#80 step 2c). Offline: fake probes, no desktop."""
import json
import os
import re
import subprocess

import pytest

from oolite_ui_test_framework import probes, registry
from oolite_ui_test_framework.probes import __main__ as observe_cmd
from oolite_ui_test_framework.probes.common import Obs, Plugin, Probe
from oolite_ui_test_framework.probes.gnome import ObserveError, parse_observe

PKG = os.path.dirname(os.path.dirname(probes.__file__))
STAGES = os.path.join(os.path.dirname(os.path.dirname(PKG)), "stages")
SCREEN = {"UITEST_SCREEN": "1920x1080"}


def fake(name, obs, **kw):
    """A plugin whose probe always answers obs (an Obs, None, or a list of answers given in turn, the last repeated)."""
    answers = obs if isinstance(obs, list) else [obs]
    class P(Probe):
        def observe(self, missing=None):
            return answers.pop(0) if len(answers) > 1 else answers[0]
    return Plugin(name=name, make_probe=lambda env, backend, **_: P(), **kw)


@pytest.fixture
def found(monkeypatch):
    """Install fake plugins: found(name=plugin, ...)."""
    def install(**plugins):
        monkeypatch.setattr(observe_cmd, "plugins", lambda: dict(plugins))
    return install


def run(argv, capsys, env=SCREEN):
    observe_cmd.main(["observe"] + argv, env=env)
    return json.loads(capsys.readouterr().out.strip())


# --- the JSON ----------------------------------------------------------------------------------------------------------------

def test_a_field_no_probe_measured_is_null_and_parse_observe_reads_it_back_as_unknown():
    o = Obs(outer=(10, 20, 800, 600), source="compositor")   # e.g. a probe that only knows the geometry
    line = observe_cmd.to_observe_json(o, (1920, 1080))
    w = json.loads(line)["windows"][0]
    assert {k: w[k] for k in ("decorated", "focus", "fullscreen", "maximized", "title_bar", "buffer", "content")} == dict.fromkeys(
        ("decorated", "focus", "fullscreen", "maximized", "title_bar", "buffer", "content"))
    back = parse_observe(line)
    assert (back.framed, back.focused, back.fullscreen, back.client, back.outer) == (None, None, None, None, (10, 20, 800, 600))


def test_title_bar_comes_from_the_content_offset_and_framed_falls_back_to_decorated_without_it():
    framed = Obs(framed=0, outer=(0, 0, 800, 637), client=(0, 37, 800, 600))   # the probe says unframed, the rectangles say 37 px
    assert json.loads(observe_cmd.to_observe_json(framed, (1920, 1080)))["windows"][0]["title_bar"] == 37
    assert parse_observe(observe_cmd.to_observe_json(framed, (1920, 1080))).framed == 1   # parse_observe trusts title_bar first
    no_rects = Obs(framed=1, outer=(0, 0, 800, 600))
    assert parse_observe(observe_cmd.to_observe_json(no_rects, (1920, 1080))).framed == 1


@pytest.mark.parametrize("field,value,msg", [
    ("focus", "yes", r"windows\[0\]\.focus is 'yes', not true, false or null"),
    ("title_bar", -1, r"title_bar is -1, not a whole number >= 0 or null"),
    ("content", [1, 2], r"content is \[1, 2\], not \[x, y, w, h\]"),
    ("frame", None, r"frame is None, not \[x, y, w, h\]"),   # frame is the one rectangle that must be known
])
def test_parse_observe_still_names_the_field_that_is_wrong(field, value, msg):
    d = json.loads(observe_cmd.to_observe_json(Obs(framed=1, focused=1, outer=(0, 0, 8, 6), client=(0, 1, 8, 5)), (1920, 1080)))
    d["windows"][0][field] = value
    with pytest.raises(ObserveError, match=msg): parse_observe(json.dumps(d))


def test_a_flag_left_out_is_an_error_not_unknown():
    d = json.loads(observe_cmd.to_observe_json(Obs(outer=(0, 0, 8, 6)), (1920, 1080)))
    del d["windows"][0]["fullscreen"]
    with pytest.raises(ObserveError, match="fullscreen is None"): parse_observe(json.dumps(d))


# --- the command -------------------------------------------------------------------------------------------------------------

def test_several_probes_merge_as_the_tests_merge_them_and_name_fields_limits_one(found, capsys):
    found(kwin=fake("kwin", Obs(framed=1, focused=0, outer=(1, 1, 1, 1), fullscreen=1)),
          geo=fake("geo", Obs(framed=0, focused=1, outer=(0, 0, 800, 637), client=(0, 37, 800, 600), fullscreen=0)))
    w = run(["kwin:framed", "geo", "--wait", "0", "--settle", "0"], capsys)["windows"][0]
    assert (w["decorated"], w["focus"], w["fullscreen"], w["frame"], w["content"]) == (True, True, False, [0, 0, 800, 637], [0, 37, 800, 600])


def test_the_client_is_x11_when_an_x11_probe_watches_it(found, capsys):
    o = Obs(outer=(0, 0, 8, 6), win=7, source="compositor")   # weston also sets win: that is not what makes it X11
    found(x11=fake("x11", o), weston=fake("weston", o))
    assert run(["x11", "--wait", "0", "--settle", "0"], capsys, env=dict(SCREEN, DISPLAY=":0"))["windows"][0]["client"] == "x11"
    assert run(["weston", "--wait", "0", "--settle", "0"], capsys)["windows"][0]["client"] == "wayland"


def test_the_screen_is_the_probe_monitor_else_uitest_screen(found, capsys):
    found(p=fake("p", Obs(outer=(0, 0, 8, 6), mon=(0, 0, 2560, 1440))))
    assert run(["p", "--wait", "0", "--settle", "0"], capsys, env={})["screen"] == [2560, 1440]


def test_without_a_monitor_the_screen_is_the_x_root_window():
    """The x11 probe gives no monitor, and a test or stage container has no UITEST_SCREEN: the smoke run's openbox failed so."""
    x = type("X", (), {"root_id": lambda self: 1, "abs_geom": lambda self, w: (0, 0, 1920, 1080) if w == 1 else None})()
    assert observe_cmd.screen_size(Obs(outer=(0, 0, 8, 6)), {}, x) == (1920, 1080)
    with pytest.raises(SystemExit, match="UITEST_SCREEN is not WxH"):
        observe_cmd.screen_size(Obs(), {}, type("X", (), {"root_id": lambda self: 0, "abs_geom": lambda self, w: None})())


def test_it_waits_for_a_window_with_a_size_then_settles_then_looks_again():
    p = fake("p", [None, Obs(), Obs(outer=(0, 0, 0, 0)), Obs(outer=(0, 0, 800, 600)), Obs(outer=(5, 5, 800, 600))]).make_probe(None, None)
    t = [0.0]; slept = []
    def sleep(s): slept.append(s); t[0] += s
    o = observe_cmd.wait_for_window([("p", p, None)], wait=10, settle=3, sleep=sleep, clock=lambda: t[0])
    assert o.outer == (5, 5, 800, 600) and slept == [0.5, 0.5, 0.5, 3]   # no window, no size, 0x0, then there: settle, look again


def test_it_gives_up_after_wait_seconds_prints_game_false_and_exits_1(found, capsys):
    found(p=fake("p", None))
    t = [0.0]
    def sleep(s): t[0] += s
    assert observe_cmd.wait_for_window([("p", observe_cmd.plugins()["p"].make_probe(None, None), None)], 2, 5, sleep, lambda: t[0]) is None
    assert t[0] == 2.0   # no settling without a window
    with pytest.raises(SystemExit, match="no game window after 0 s. Is the game running"): observe_cmd.main(["observe", "p", "--wait", "0"], env=SCREEN)
    assert json.loads(capsys.readouterr().out) == {"screen": [1920, 1080], "game": False, "windows": []}


@pytest.mark.parametrize("argv,msg", [
    (["p", "--wait", "-1"], "whole numbers of seconds, 0 or more"),
    (["p", "--screenshot", "/no/such/folder/a.png"], "folder /no/such/folder does not exist or is not writable"),
    (["nosuch"], "no probe 'nosuch' .have: p."),
])
def test_bad_arguments_say_what_is_wrong_before_looking(found, argv, msg):
    found(p=fake("p", None))
    with pytest.raises(SystemExit, match=msg): observe_cmd.main(["observe"] + argv, env=SCREEN)


def test_without_observe_or_a_spec_it_prints_the_usage():
    with pytest.raises(SystemExit, match="usage: .*observe SPEC"): observe_cmd.main([], env=SCREEN)
    with pytest.raises(SystemExit, match="usage: .*observe SPEC"): observe_cmd.main(["look"], env=SCREEN)
    with pytest.raises(SystemExit): observe_cmd.main(["observe"], env=SCREEN)   # argparse: SPEC is required


def test_an_x_probe_without_display_is_refused_and_x_probes_share_one_backend():
    made = []
    x = Plugin(name="x", make_probe=lambda env, backend, **_: Probe(), x_backend=lambda env: made.append(1) or object())
    with pytest.raises(SystemExit, match="probe x needs an X display, and DISPLAY is not set"): observe_cmd.make_probes(["x"], {}, {"x": x})
    _, backend = observe_cmd.make_probes(["x", "x:framed"], {"DISPLAY": ":0"}, {"x": x})
    assert backend is not None and made == [1]


# --- screenshots -------------------------------------------------------------------------------------------------------------

def test_screenshots_are_refused_where_another_client_would_stop_the_session(found, capsys, tmp_path):
    found(weston=fake("weston", Obs(outer=(0, 0, 8, 6)), outside_shots=probes.plugins()["weston"].outside_shots))
    with pytest.raises(SystemExit, match=r"no screenshots here: .*VNC client.*#53"):
        observe_cmd.main(["observe", "weston", "--wait", "0", "--settle", "0", "--screenshot", str(tmp_path / "a.png")], env=SCREEN)
    assert json.loads(capsys.readouterr().out)["game"] is True   # the observation still comes first
    assert probes.plugins()["weston"].outside_shots


def test_a_capture_backend_grabs_the_screen_and_the_content_area(found, capsys, tmp_path, monkeypatch):
    grabbed = []
    class B:
        def grab_area(self, box): grabbed.append(box); return (b"\0" * 4 * box[2] * box[3], box[2], box[3])
    found(c=fake("c", Obs(outer=(0, 0, 4, 3), client=(0, 1, 4, 2)), make_backend=lambda probe, env: B()))
    saved = []
    from oolite_ui_test_framework import png
    monkeypatch.setattr(png, "write_png", lambda path, *shot: saved.append(path))
    run(["c", "--wait", "0", "--settle", "0", "--screenshot", str(tmp_path / "s.png"), "--window-shot", str(tmp_path / "w.png")], capsys,
        env={"UITEST_SCREEN": "4x3"})
    assert grabbed == [(0, 0, 4, 3), (0, 1, 4, 2)] and saved == [str(tmp_path / "s.png"), str(tmp_path / "w.png")]


def test_an_x_session_that_cannot_grab_says_so():
    with pytest.raises(SystemExit, match="cannot grab windows .python-xlib is missing"): observe_cmd.shot_backend([], object(), {}, {})


def test_a_failed_screenshot_or_no_window_for_window_shot_exits_1(found, capsys, tmp_path):
    found(c=fake("c", Obs(outer=(0, 0, 4, 3)), make_backend=lambda probe, env: type("B", (), {"grab_area": lambda self, box: None})()))
    with pytest.raises(SystemExit, match="the whole-screen screenshot failed"):
        observe_cmd.main(["observe", "c", "--wait", "0", "--settle", "0", "--screenshot", str(tmp_path / "s.png")], env=SCREEN)
    found(c=fake("c", None, make_backend=lambda probe, env: object()))
    with pytest.raises(SystemExit, match="no game window to take a --window-shot of"):
        observe_cmd.main(["observe", "c", "--wait", "0", "--window-shot", str(tmp_path / "w.png")], env=SCREEN)


# --- the observe.sh scripts --------------------------------------------------------------------------------------------------

def _thin_specs(path):
    """observe.sh -> (native specs, x11 specs) if it is a probes_observe script, else None (GNOME's asks GNOME Shell)."""
    m = re.search(r'^probes_observe "([^"]*)" "([^"]*)" "\$@"$', open(path).read(), re.M)
    return (m[1].split(), m[2].split()) if m else None


def _resolve(cell, stage="observe"):
    r = subprocess.run([os.path.join(STAGES, "resolve.sh"), *cell, stage], capture_output=True, text=True, env=dict(os.environ, UITEST_STAGES=STAGES))
    return r.stdout.strip() if r.returncode == 0 else None


@pytest.mark.parametrize("name", [n for n, e in registry.load()[0].items() if e.kind != "host"])
def test_every_environment_has_an_observe_stage_using_the_probes_its_tests_use(name):
    """The drift check that needs no desktop: the observe.sh an environment resolves to runs exactly its environments.toml probes
    for its game mode. tests/ui/preconditions checks the live answers agree."""
    e = registry.load()[0][name]
    path = _resolve(e.stage_cell)
    assert path, "%s: no observe.sh for %s: add stages/desktops/%s/%s/observe.sh (stages/README.md)" % ((name, e.stage_cell) + e.stage_cell[1:])
    specs = _thin_specs(path)
    if specs is None:
        assert e.probes == ["gnome"] and path.endswith("desktops/gnome/wayland/observe.sh"), "%s: %s is not a probes_observe script" % (name, path)
    else:
        assert specs[e.game_mode == "x11"] == e.probes, "%s: %s runs %s for a %s game, environments.toml says %s" % (
            name, os.path.relpath(path, STAGES), specs[e.game_mode == "x11"], e.game_mode, e.probes)


def _sh(script, *args, **env):
    full = dict(dict(PATH=os.environ["PATH"], UITEST_STAGES=STAGES, UITEST_DESKTOP="kwin", UITEST_GAME_EXTERNAL="1"), **env)
    return subprocess.run(["bash", os.path.join(STAGES, script), *args], capture_output=True, text=True, env=full)


@pytest.fixture
def state(tmp_path):
    return dict(UITEST_STATE=str(tmp_path / "state.env"), UITEST_LOGS=str(tmp_path / "logs"))


def test_observe_sh_refuses_splash_a_bad_game_mode_and_a_mode_with_no_probe(state):
    r = _sh("desktops/kwin/wayland/observe.sh", "--splash", **state)
    assert r.returncode == 1 and "--splash is GNOME only" in r.stderr
    r = _sh("desktops/kwin/wayland/observe.sh", GAME_MODE="sdl", **state)
    assert r.returncode == 1 and "GAME_MODE is 'sdl', not native or x11" in r.stderr
    r = _sh("desktops/mutter/wayland/observe.sh", UITEST_DESKTOP="mutter", GAME_MODE="native", **state)
    assert r.returncode == 1 and "no probe watches a native game on mutter" in r.stderr and "--game x11" in r.stderr


def test_observe_sh_says_how_to_make_the_framework_importable(state):
    r = _sh("sessions/x11/observe.sh", PYTHONPATH="/nowhere", **state)
    assert r.returncode == 1 and "cannot import oolite_ui_test_framework: set PYTHONPATH" in r.stderr


def test_observe_sh_passes_its_options_to_the_command_with_this_mode_s_probes(state):
    r = _sh("desktops/kwin/wayland/observe.sh", "--wait", "0", GAME_MODE="x11", PYTHONPATH=os.path.dirname(PKG), **state)
    # the command got this mode's probes (kwin:framed,focused x11): the x11 one is refused here, with no display
    assert r.returncode == 1 and "probe x11 needs an X display, and DISPLAY is not set" in r.stderr, r.stderr


def test_observe_sh_checks_the_desktop_when_the_stages_launched_the_game(state):
    r = subprocess.run(["bash", os.path.join(STAGES, "sessions/x11/observe.sh")], capture_output=True, text=True,
                       env=dict(PATH=os.environ["PATH"], UITEST_STAGES=STAGES, UITEST_SESSION="x11", **state))
    assert r.returncode == 1 and "no desktop running (DISPLAY not set" in r.stderr


# --- the agreement check (preconditions.observe_stage_agrees, run live by tests/ui/preconditions) ------------------------------

class FakeSession:
    def __init__(self, env_name, *obs):
        self.env = registry.load()[0][env_name]; self.answers = list(obs)
    def observe(self, cheap_only=False):
        return self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]


def stage_said(obs, client="wayland", rc=0, stderr=""):
    def run(cmd, env, **kw):
        run.cmd, run.env = cmd, env
        return subprocess.CompletedProcess(cmd, rc, "" if obs is None else observe_cmd.to_observe_json(obs, (1920, 1080), client) + "\n", stderr)
    return run


WIN = Obs(framed=1, focused=1, outer=(0, 0, 800, 637), client=(0, 37, 800, 600), fullscreen=0)


def test_agreement_runs_the_environment_s_observe_stage_with_its_cell_and_game_mode():
    from oolite_ui_test_framework import preconditions as pre
    run = stage_said(WIN, "x11")
    assert pre.observe_stage_agrees(FakeSession("kwin-xwayland", WIN), run) is None
    assert run.cmd[0].endswith("stages/bin/stage.sh") and run.cmd[1:] == ["observe", "--wait", "0", "--settle", "0"]
    assert {k: run.env[k] for k in ("UITEST_DISTRO", "UITEST_DESKTOP", "UITEST_SESSION", "GAME_MODE", "UITEST_GAME_EXTERNAL")} == {
        "UITEST_DISTRO": "wayland", "UITEST_DESKTOP": "kwin", "UITEST_SESSION": "wayland", "GAME_MODE": "x11", "UITEST_GAME_EXTERNAL": "1"}
    assert run.env["PYTHONPATH"].split(os.pathsep)[0] == os.path.dirname(PKG)


def test_agreement_fails_with_both_views_and_tolerates_a_window_that_changed_during_the_check():
    from oolite_ui_test_framework import preconditions as pre
    moved = Obs(framed=1, focused=1, outer=(5, 0, 800, 637), client=(5, 37, 800, 600), fullscreen=0)
    why = pre.observe_stage_agrees(FakeSession("kwin-native", WIN), stage_said(moved))
    assert why.startswith("observe.sh (kwin wayland, game native) saw [") and '"frame": [5, 0, 800, 637]' in why and "probes (kwin) saw" in why
    assert pre.observe_stage_agrees(FakeSession("kwin-native", WIN, moved), stage_said(moved)) is None   # it moved: matches "after"
    assert "observe.sh failed (exit 1): probe x11 needs an X display" in pre.observe_stage_agrees(
        FakeSession("openbox", WIN), stage_said(None, rc=1, stderr="stage observe: sessions/x11/observe.sh\nprobe x11 needs an X display"))


def test_agreement_does_not_apply_where_observe_sh_is_the_tests_own_probe_or_there_are_no_stages():
    from oolite_ui_test_framework import preconditions as pre
    def never(*a, **kw): raise AssertionError("must not run")
    assert pre.observe_stage_agrees(FakeSession("gnome-wayland-native", WIN), never) is None
    assert pre.observe_stage_agrees(FakeSession("host-x11", WIN), never) is None


# --- nothing left running (#134) -----------------------------------------------------------------------------------------------

def closing(name, obs, closed, **kw):
    """fake(), whose probe records its close() in `closed`."""
    import dataclasses
    pl = fake(name, obs, **kw); make = pl.make_probe
    def make_probe(env, backend, **k):
        probe = make(env, backend); probe.close = lambda: closed.append(name); return probe
    return dataclasses.replace(pl, make_probe=make_probe)


@pytest.mark.parametrize("argv,outcome", [
    (["p", "--wait", "0", "--settle", "0"], None),                                   # printed the window
    (["p", "--wait", "0"], "no game window"),                                          # none: exit 1
    (["p", "--wait", "0", "--settle", "0", "--screenshot", "SHOT"], "no screenshots here"),   # refused screenshot
])
def test_probes_observe_closes_its_probes_on_every_way_out(found, capsys, tmp_path, argv, outcome):
    closed = []; win = None if outcome == "no game window" else Obs(outer=(0, 0, 8, 6))
    found(p=closing("p", win, closed, outside_shots="no grab here" if outcome == "no screenshots here" else ""))
    argv = [str(tmp_path / "s.png") if x == "SHOT" else x for x in argv]
    if outcome:
        with pytest.raises(SystemExit, match=outcome): observe_cmd.main(["observe"] + argv, env=SCREEN)
    else:
        observe_cmd.main(["observe"] + argv, env=SCREEN)
    assert closed == ["p"]


def test_a_probe_made_before_a_later_spec_fails_is_closed():
    closed = []
    found = {"k": closing("k", None, closed), "x": Plugin(name="x", make_probe=lambda env, backend, **_: Probe(), x_backend=lambda env: object())}
    with pytest.raises(SystemExit, match="needs an X display"): observe_cmd.make_probes(["k", "x"], {}, found)
    assert closed == ["k"]


@pytest.fixture
def private_bus():
    """A session bus of the test's own (dbus-daemon), so dbus-monitor stays up until someone stops it, and nothing reaches the desktop's."""
    import shutil
    if not all(shutil.which(t) for t in ("dbus-daemon", "dbus-monitor", "dbus-send")):
        pytest.skip("NOT MEASURABLE here: dbus-daemon, dbus-monitor or dbus-send missing (the Docker suite image has them)")
    d = subprocess.Popen(["dbus-daemon", "--session", "--nofork", "--print-address"], stdout=subprocess.PIPE, text=True)
    try: yield d.stdout.readline().strip()
    finally: d.terminate(); d.wait(timeout=5)


def test_a_real_kwin_probe_leaves_no_dbus_monitor_behind(private_bus):
    """The real probe: the dbus-monitor it starts is still running until probes observe stops it."""
    import unittest.mock as mock
    from oolite_ui_test_framework.probes import kwin
    made = []
    class Recording(kwin.KWinProbe):
        def __init__(self, *a, **k):
            super().__init__(*a, **k); made.append(self)
            assert self.proc.poll() is None, "dbus-monitor did not stay up: the test would prove nothing"
    env = dict(os.environ, UITEST_SCREEN="800x600", DBUS_SESSION_BUS_ADDRESS=private_bus)
    with mock.patch.object(kwin, "KWinProbe", Recording), pytest.raises(SystemExit, match="no game window"):
        observe_cmd.main(["observe", "kwin", "--wait", "0"], env=env)
    assert len(made) == 1 and made[0].proc.wait(timeout=5) is not None
