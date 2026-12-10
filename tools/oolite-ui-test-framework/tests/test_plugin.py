"""The pytest layer, exercised with pytester: the real game tests (app/ and window/) against FAKE launch fixtures (no display, no game)."""
import os
import re

import pytest

from oolite_ui_test_framework import pass_fail

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GAME_TESTS = os.path.join(os.path.dirname(os.path.dirname(ROOT)), "tests", "ui")

CONFTEST = '''
import sys, types, os
import pytest
sys.path.insert(0, %r + '/src')
pytest_plugins = ["oolite_ui_test_framework.plugin"]
LOG = %r

def _rec(case, **kw):
    r = dict(wm=case.env, build=case.label, run=case.run, screen="3840x1080", frame=1, focus=1, exited=0, dx=0, dy=0, centred=1, splash_dx=0, splash_dy=0, tol=40,
             outer="1280x720+1280+180", mon="3840x1080+0+0", splash_outer="768x768+1536+156")
    if case.label == "new": r.update(frame=0)                    # the candidate has no frame
    if case.label == "na": r.update(focus="NA")                  # focus cannot be observed
    r.update(kw); return r

@pytest.fixture(scope="module")
def launched_game(case):
    open(LOG, "a").write("launch %%s %%s\\n" %% (case.label, case.run))
    from oolite_ui_test_framework import geometry, plugin
    rec = geometry.apply(_rec(case)); plugin.STATE.launches[(case.env, case.label, case.run)] = rec
    return rec

@pytest.fixture(scope="module")
def env_session(case):
    return types.SimpleNamespace(primary=(0, 0, 3840, 1080), env=types.SimpleNamespace(kind="x11"))

class Fresh:
    def __init__(self, case): self.case = case
    def toggle(self):
        open(LOG, "a").write("fresh %%s %%s\\n" %% (self.case.label, self.case.run))
        from oolite_ui_test_framework import geometry, plugin
        rec = geometry.apply(_rec(self.case, t_ok=1, t_method="key", t_frame=1, t_focus=1, t_dx=0, t_dy=0, t_centred=1))
        plugin.STATE.toggles[(self.case.env, self.case.label, self.case.run)] = rec
        return rec

@pytest.fixture
def fresh_game(case): return Fresh(case)
'''


@pytest.fixture
def project(pytester, tmp_path):
    log = str(tmp_path / "launches.log")
    pytester.makeconftest(CONFTEST % (ROOT, log))
    src = "".join(open(os.path.join(GAME_TESTS, d, f)).read() + "\n" for d, f in (("app", "test_launch.py"), ("window", "test_window_manager.py")))
    pytester.makepyfile(test_gamecopy=src)
    app = tmp_path / "Oolite.AppImage"; app.write_text("x")
    args = ["--ui-env", "marco", "--ui-runs", "2", "--ui-app=%s" % app,
            "--ui-raw=%s" % (tmp_path / "out.raw"), "--junitxml=%s" % (tmp_path / "j.xml"), "-p", "no:randomly"]
    return pytester, args, tmp_path


BUILDS = ("base", "new", "na")


def run_builds(pt, *args):
    """One pytest invocation per build (the plugin tests one AppImage at a time), all appending to the same raw file: -> joined stdout."""
    return "".join(pt.runpytest(*args, "--ui-label", b).stdout.str() for b in BUILDS)


def test_ids_outcomes_and_skip_reasons(project):
    pt, args, tmp = project
    base, new, na = (pt.runpytest("-v", "-rs", *args, "--ui-label", b).stdout.str() for b in BUILDS)
    assert "test_gets_focus[marco-x11-run1] PASSED" in base
    assert "test_has_frame[marco-x11-run2] FAILED" in new
    assert "test_gets_focus[marco-x11-run1] SKIPPED" in na and "SKIPPED [2] " in na and "NOT MEASURABLE: keyboard focus cannot be observed" in na
    assert "test_f12_toggle[marco-x11-run1] SKIPPED" in base and "NOT TESTED: toggle not run in this data" in base        # no --ui-toggle


def test_one_launch_per_case_and_once_per_build_checks(project):
    pt, args, tmp = project
    out = run_builds(pt, "-v", *args)
    launches = open(tmp / "launches.log").read().splitlines()
    assert len(launches) == 6 and len(set(launches)) == 6            # 3 builds x 2 runs: shared by 5 read-only tests each
    assert out.count("test_environment_started[marco-x11-run1]") == 3 and "test_environment_started[marco-x11-run2]" not in out


def test_toggle_gets_its_own_launch(project):
    pt, args, tmp = project
    run_builds(pt, "--ui-toggle", *args)
    log = open(tmp / "launches.log").read().splitlines()
    # two toggle tests (F12, and F12 with the saved window larger than the screen), each a fresh launch: 2 x 3 builds x 2 runs
    assert sum(1 for l in log if l.startswith("fresh")) == 12 and sum(1 for l in log if l.startswith("launch")) == 6


def test_raw_file_is_result_compatible_and_has_test_lines(project):
    pt, args, tmp = project
    run_builds(pt, "--ui-toggle", *args)
    raw = open(tmp / "out.raw").read().splitlines()
    res = [l for l in raw if l.startswith("RESULT")]
    assert len(res) == 6 and any("build=new run=1 screen=3840x1080 frame=0" in l or ("build=new" in l and "frame=0" in l) for l in res)
    na = [l for l in res if "build=na" in l][0]
    assert "focus=NA" in na and "t_ok=1" in na
    tests = [l for l in raw if l.startswith("TEST")]
    assert any(re.search(r"test=test_gets_focus column=focus window=main outcome=skipped start=\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ secs=[\d.]+ reason=NOT MEASURABLE", l) for l in tests)
    assert any("test=test_has_frame column=title_bar window=main outcome=failed" in l and "build=new" in l for l in tests)
    assert os.path.exists(tmp / "j.xml")


def test_every_test_line_records_its_screen_size(project):
    """TEST lines carry screen=, as RESULT lines do, so the report can tell the sizes of one environment apart."""
    pt, args, tmp = project
    pt.runpytest(*args, "--ui-label", "x", "--ui-screen", "2560x1440")
    tests = [l for l in open(tmp / "out.raw").read().splitlines() if l.startswith("TEST")]
    assert tests and all(re.match(r"TEST wm=marco build=x screen=2560x1440 run=[12] test=", l) for l in tests)


def test_a_runs_lines_are_written_as_soon_as_its_last_test_finishes(project):
    """Not batched at the end: while run 2 is going, run 1's RESULT and TEST lines are already in the raw file."""
    pt, args, tmp = project
    raw = str(tmp / "out.raw")
    pt.makepyfile(test_gamecopy="""
import os
def test_has_frame(launched_game): pass
def test_raw_so_far(case):
    so_far = open(%r).read() if os.path.exists(%r) else ""
    assert ("build=x screen=3840x1080 run=1 test=test_has_frame" in so_far) == (case.run == 2)
""" % (raw, raw))
    pt.runpytest(*args, "--ui-label", "x").assert_outcomes(passed=4)
    lines = open(raw).read().splitlines()
    assert [l.split()[0] for l in lines if " run=1 " in l + " "].count("RESULT") == 1 and sum(l.startswith("RESULT") for l in lines) == 2


def test_app_only_runs_still_get_a_result_line(project):
    """A run of only `app` tests (no shared launch) still writes RESULT lines, with the title-menu outcome as the renders criterion."""
    pt, args, tmp = project
    pt.makepyfile(test_gamecopy="def test_title_menu_is_displayed(case):\n    assert case.label != 'new'\n")
    run_builds(pt, *args)
    res = [l for l in open(tmp / "out.raw").read().splitlines() if l.startswith("RESULT")]
    assert len(res) == 6 and all("exited=NA" in l for l in res)
    assert all(("renders=0" in l) == ("build=new" in l) for l in res)


def test_every_test_function_gets_the_same_case_object(project):
    """pytest 7 reuses a session fixture only for the identical param (`is`): equal but new Case objects per test function relaunched the
    shared game before every test on the Debian image."""
    pt, args, tmp = project
    items, _ = pt.inline_genitems(*[a for a in args if not a.startswith("--junitxml")])
    by_run = {}
    for i in items:
        c = i.callspec.params["case"]; by_run.setdefault(c.run, set()).add(id(c))
    assert sorted(by_run) == [1, 2] and all(len(ids) == 1 for ids in by_run.values())


def test_shared_launch_tests_run_together_before_private_launches(project):
    """A private launch suspends the shared one, so in each run every launched_game test comes before the first other test."""
    pt, args, tmp = project
    pt.makepyfile(test_private="def test_private_first(case, fresh_game): pass\n")
    rec = pt.inline_run("--collect-only", *[a for a in args if not a.startswith("--junitxml")])
    items = rec.getcalls("pytest_collection_finish")[0].session.items   # the final order (inline_genitems gives collection order)
    for run in (1, 2):
        shared = ["launched_game" in i.fixturenames for i in items if i.callspec.params["case"].run == run]
        assert any(shared) and not all(shared) and shared == sorted(shared, reverse=True)
    assert [i.callspec.params["case"].run for i in items] == sorted(i.callspec.params["case"].run for i in items)


@pytest.mark.parametrize("sel,name,count", [(["-m", "family_marco"], "test_has_frame", 2), (["-m", "family_kwin"], "test_has_frame", 0),
                                             (["-m", "session_x11"], "test_has_frame", 2), (["-k", "test_gets_focus and run2"], "test_gets_focus", 1)])
def test_markers_and_k_select(project, sel, name, count):
    pt, args, tmp = project
    assert pt.runpytest(*sel, "--collect-only", "-q", *args).stdout.str().count(name + "[") == count


def test_report_from_the_raw_file(project):
    from oolite_ui_test_framework import report
    pt, args, tmp = project
    run_builds(pt, "--ui-toggle", *args)
    md = tmp / "r.md"
    report.main([str(tmp / "out.raw"), str(md), "--control", "base", "--candidates", "new", "--minruns", "2", "--registry", os.path.join(ROOT, "environments.toml")])
    text = md.read_text()
    assert "has_frame" in text and "gets_focus" in text and "game_window_centred" in text and "f12_toggle" in text   # columns are the test names


def test_case_ids():
    assert pass_fail.case_id("marco", 3, "X11") == "marco-x11-run3"
    assert pass_fail.case_id("kwin-xwayland", 1, "XWayland") == "kwin-xwayland-run1"
    assert pass_fail.case_id("mutter-native", 1, "Wayland native") == "mutter-native-run1"


def test_one_build_per_invocation_and_its_label(project):
    """The plugin knows one build only: the label comes from --ui-label, else from the AppImage's file name."""
    pt, args, tmp = project
    pt.runpytest(*args)
    res = [l for l in open(tmp / "out.raw").read().splitlines() if l.startswith("RESULT")]
    assert len(res) == 2 and all(" build=Oolite " in " %s " % l or "build=Oolite " in l for l in res)


def test_outcome_checks_map_to_skip_fail_pass():
    ok = {"frame": "1", "exited": "0"}
    assert pass_fail.check_frame(ok)[0] == "passed" and pass_fail.check_frame({"frame": "0", "exited": "0"})[0] == "failed"
    assert pass_fail.check_frame({"frame": "NA", "exited": "0"}) == ("skipped", "NOT MEASURABLE: the window frame cannot be observed in this environment")
    assert pass_fail.check_frame({"frame": "0", "exited": "1"})[0] == "failed"
    assert pass_fail.check_f12_toggle({"t_ok": "0"})[0] == "failed" and pass_fail.check_f12_toggle({})[0] == "skipped"
    assert pass_fail.check_f12_toggle({"t_ok": "1", "t_frame": "1", "t_focus": "0", "t_centred": "1"})[1].endswith("focus")


def test_a_black_first_screenshot_is_looked_at_again(monkeypatch, tmp_path):
    """KWin on XWayland can give an all-black window until the first frame is presented: that must not count as 'renders = black'."""
    import types
    from oolite_ui_test_framework import plugin
    black = (64, 64, bytes(64 * 64 * 3))
    lit = (64, 64, bytes((i * 37) % 256 for i in range(64 * 64 * 3)))
    shots = iter([black, black, lit, lit, lit])
    backend = types.SimpleNamespace(grab=lambda w: next(shots))
    session = types.SimpleNamespace(backend=backend, window_id=lambda: 5)
    cfg = types.SimpleNamespace(getoption=lambda name: "")
    monkeypatch.setattr(plugin.time, "sleep", lambda s: None)
    out = plugin._render_fields(session, types.SimpleNamespace(dir=str(tmp_path)), {}, cfg, types.SimpleNamespace(env="e", label="b", run=1))
    assert out["render"] == "ok"


def test_a_window_that_stays_black_is_still_reported_black(monkeypatch, tmp_path):
    import types
    from oolite_ui_test_framework import plugin
    black = (64, 64, bytes(64 * 64 * 3))
    clock = iter(range(0, 1000, 3))
    monkeypatch.setattr(plugin.time, "sleep", lambda s: None)
    monkeypatch.setattr(plugin.time, "monotonic", lambda: next(clock))
    session = types.SimpleNamespace(backend=types.SimpleNamespace(grab=lambda w: black), window_id=lambda: 5)
    out = plugin._render_fields(session, types.SimpleNamespace(dir=str(tmp_path)), {}, types.SimpleNamespace(getoption=lambda n: ""), types.SimpleNamespace(env="e", label="b", run=1))
    assert out["render"] == "black"


def test_key_driven_tests_run_on_kwin_xwayland_through_fake_input(project):
    pt, args, tmp = project
    args = [a if a != "marco" else "kwin-xwayland" for a in args] + ["--ui-toggle"]
    out = pt.runpytest("-v", "-rs", *args).stdout.str()
    assert "test_f12_toggle[kwin-xwayland" in out and "NOT MEASURABLE: injected keys" not in out


def test_a_precondition_failing_in_setup_is_that_tests_failure_not_a_hard_error(project):
    pt, args, tmp = project
    pt.makepyfile(test_pre=(
        "import pytest\n"
        "from oolite_ui_test_framework import preconditions\n"
        "@pytest.fixture\n"
        "def needs_tool(case): preconditions.require('input_tool', 'xdotool is not installed in this image')\n"
        "def test_keys(needs_tool): pass\n"))
    out = pt.runpytest(*args, "--ui-label", "base", "-k", "test_keys").stdout.str()
    tests = [l for l in open(tmp / "out.raw").read().splitlines() if l.startswith("TEST") and "test=test_keys" in l]
    assert tests and all("outcome=failed" in l and "reason=PRECONDITION input_tool: xdotool is not installed" in l for l in tests), out
    assert "setup failed" not in out


@pytest.mark.parametrize("phase", ["setup", "call"])
def test_precondition_exception_keeps_its_message_and_counts_as_a_test_failure(project, phase):
    pt, args, tmp = project
    check = "preconditions.check('window_size_as_requested', 'expected 1280x720, got 1920x1080')"
    source = "import pytest\nfrom oolite_ui_test_framework import preconditions\n"
    if phase == "setup":
        source += "@pytest.fixture\ndef sized_window(case): " + check + "\ndef test_click(sized_window): pass\n"
    else:
        source += "def test_click(case): " + check + "\n"
    pt.makepyfile(test_pre=source)

    out = pt.runpytest(*args, "--ui-label", "base", "-k", "test_click").stdout.str()

    raw = (tmp / "out.raw").read_text()
    tests = [l for l in raw.splitlines() if l.startswith("TEST") and "test=test_click" in l]
    assert len(tests) == 2, out
    assert all("outcome=failed" in l and
               "reason=PRECONDITION window_size_as_requested: expected 1280x720, got 1920x1080" in l
               for l in tests), out
    assert not any(l.startswith("HARD") for l in raw.splitlines()), raw
    assert "test_click" in out and "test_click                   0/2 (FAIL)" in out


def test_the_gnome_stages_cells_turn_on_sdl_event_logging_for_the_game(monkeypatch):
    """Where clicks are followed hop by hop (UITEST_POINTER_LOG, the GNOME stages cells, #128), SDL logs the events it hands the game."""
    from oolite_ui_test_framework import plugin
    cfg = type("C", (), {"getoption": lambda self, n: {"--ui-logs": "", "--ui-game-arg": [], "--ui-screen": "1920x1080"}[n]})()
    case = type("K", (), {"app": "/x/Oolite.AppImage", "env": "gnome-wayland-x11", "label": "b", "run": 1})()
    s = type("S", (), {"game_env": {"SDL_VIDEODRIVER": "x11"}, "primary": (0, 0, 1920, 1080)})()
    monkeypatch.delenv("UITEST_POINTER_LOG", raising=False)
    assert plugin._game(cfg, case, s, "main").env == {"SDL_VIDEODRIVER": "x11"}
    monkeypatch.setenv("UITEST_POINTER_LOG", "/tmp/out/p.log")
    assert plugin._game(cfg, case, s, "main").env == {"SDL_VIDEODRIVER": "x11", "SDL_EVENT_LOGGING": "2"}
    assert s.game_env == {"SDL_VIDEODRIVER": "x11"}   # the session's own is left alone
