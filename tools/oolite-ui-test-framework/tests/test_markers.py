"""markers (#109): the matrix column, windows and smoke flag of each UI test, where each comes from, and the window rule. The resolution
rules are tested directly; collection, folder defaults, filters, the listing and enforce() through pytester (no game, no display)."""
import os
import re

import pytest

from oolite_ui_test_framework import markers, pass_fail
from oolite_ui_test_framework.markers import Column, MarkerError, Window, smoke, ui_test

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def kw(mark):
    return dict(mark.mark.kwargs)


# ---- the enums and the decorators

def test_values_have_no_spaces_and_every_member_has_a_label():
    assert all(" " not in c.value and c.label for c in Column) and all(" " not in w.value and w.label for w in Window)
    assert list(Column)[-1] == Column.UNCLASSIFIED and Column.F12.label == "F12" and Window.MAIN.label == "game window"


def test_smoke_is_ui_test_with_smoke_set_and_unset_arguments_are_left_out():
    assert kw(smoke(Column.F12)) == {"column": Column.F12, "smoke": True}
    assert kw(ui_test(window=Window.SPLASH)) == {"window": Window.SPLASH}
    assert smoke().mark.name == "ui"


@pytest.mark.parametrize("name,col", [("F12", Column.F12), ("f12_larger_than_screen", Column.F12_LARGER_THAN_SCREEN), ("title bar", Column.TITLE_BAR)])
def test_column_names_on_the_command_line(name, col):
    assert markers.parse_column(name) == col


def test_a_wrong_name_lists_the_valid_ones():
    with pytest.raises(MarkerError, match="TITLE_BAR"): markers.parse_column("titel")
    with pytest.raises(MarkerError, match="SPLASH, MAIN"): markers.parse_window("spash")


# ---- resolution: closest wins, argument by argument

def test_closest_setting_wins_argument_by_argument():
    levels = [("function", [{"column": Column.F12}]), ("class C", [{"smoke": False}]), ("module m.py", [{"smoke": True, "column": Column.KEYS}]),
              ("folder window/", [{"window": Window.SPLASH}]), ("folder ./", [{"window": Window.MAIN, "column": Column.FOCUS}])]
    ui = markers.resolve("test_x", levels)
    assert (ui.column, ui.windows, ui.smoke) == (Column.F12, (Window.SPLASH,), False)
    assert ui.source == {"column": "function", "window": "folder window/", "smoke": "class C"}


def test_defaults_unclassified_the_game_window_and_not_smoke():
    ui = markers.resolve("test_x", [("function", [])])
    assert (ui.column, ui.windows, ui.smoke) == (Column.UNCLASSIFIED, (Window.MAIN,), False) and set(ui.source.values()) == {"default"}


def test_several_windows_and_no_window():
    assert markers.resolve("t", [("f", [{"window": [Window.MAIN, Window.SPLASH]}])]).windows == (Window.SPLASH, Window.MAIN)
    assert markers.resolve("t", [("f", [{"window": []}])]).windows == ()


@pytest.mark.parametrize("args,msg", [({"column": "F12"}, "column must be a Column member"), ({"window": "splash"}, "window must be a Window"),
                                      ({"window": [Window.MAIN, "x"]}, "window must be a Window"), ({"colour": Column.F12}, "unknown argument"),
                                      ({"smoke": "yes"}, "smoke must be True or False")])
def test_a_wrong_value_is_refused_naming_where_it_was_set(args, msg):
    with pytest.raises(MarkerError, match="folder window/: .*" + msg):
        markers.resolve("t", [("folder window/", [args])])


def test_two_markers_at_one_level_may_not_disagree():
    with pytest.raises(MarkerError, match="two ui markers set column"):
        markers.resolve("t", [("function", [{"column": Column.F12}, {"column": Column.KEYS}])])


# ---- the window rule

def info(*windows):
    return markers.resolve("test_x", [("function", [{"window": list(windows)}])])


def test_a_check_on_a_window_the_test_does_not_declare_is_refused_with_the_fix():
    wins, why = markers.check_measured(info(Window.MAIN), (Window.SPLASH,))
    assert wins is None and "test_x measured the splash but declares Window.MAIN (from function): set window=Window.SPLASH" in why
    assert markers.check_measured(info(Window.SPLASH, Window.MAIN), (Window.SPLASH,)) == ((Window.SPLASH,), "")


def test_an_untagged_check_needs_exactly_one_declared_window():
    assert markers.check_measured(info(Window.SPLASH), None) == ((Window.SPLASH,), "")
    assert "must say which it measured" in markers.check_measured(info(Window.SPLASH, Window.MAIN), None)[1]
    assert "declares no window" in markers.check_measured(info(), None)[1]


def test_every_check_in_pass_fail_declares_its_window_and_its_result_still_reads_as_a_pair():
    checks = [v for k, v in vars(pass_fail).items() if k.startswith("check_")]
    assert checks and all(getattr(c, "windows", None) for c in checks), [c.__name__ for c in checks if not getattr(c, "windows", None)]
    r = pass_fail.check_splash_centred({"splash_centred": "1"})
    assert r == ("passed", "") and r.windows == (Window.SPLASH,) and pass_fail.check_frame({"frame": "1"}).windows == (Window.MAIN,)


# ---- through pytest: collection, folders, filters, the listing, enforce and the TEST lines

CONFTEST = '''
import sys
sys.path.insert(0, %r + "/src")
pytest_plugins = ["oolite_ui_test_framework.plugin"]
'''

MOD = '''
import pytest
from oolite_ui_test_framework.markers import Column, Window, smoke, ui_test
from oolite_ui_test_framework.pytest_helpers import enforce
from oolite_ui_test_framework import pass_fail

pytestmark = smoke(Column.KEYS)

@ui_test(Column.F12)
def test_func(): pass

@ui_test(window=Window.SPLASH)
class TestSplash:
    def test_in_class(self): pass
    @ui_test(Column.FOCUS, window=Window.MAIN, smoke=False)
    def test_override(self): pass

def test_module_default(): pass
'''


@pytest.fixture
def tree(pytester):
    pytester.makeconftest(CONFTEST % ROOT)
    pytester.makeini("[pytest]\naddopts = -p no:cacheprovider\n")
    pytester.makepyfile(test_mod=MOD)
    sub = pytester.mkpydir("splash")
    (sub / "conftest.py").write_text("from oolite_ui_test_framework.markers import Column, Window, ui_test\nui_defaults = ui_test(window=Window.SPLASH)\n")
    deeper = sub / "deep"; deeper.mkdir()
    (deeper / "conftest.py").write_text("from oolite_ui_test_framework.markers import Column, ui_test\nui_defaults = ui_test(Column.SPLASH_CENTRED)\n")
    (deeper / "test_deep.py").write_text("def test_deep(): pass\n")
    return pytester


def listing(pt, *args):
    out = pt.runpytest("--collect-only", "-qq", "--ui-list", *args).stdout.str()
    return {m.group(1): m.group(2) for m in re.finditer(r"::(test_\w+)\n\s+(column .*)", out)}


def test_function_class_module_and_folders_resolve_and_the_listing_says_where_each_came_from(tree):
    got = listing(tree)
    assert got["test_func"] == "column F12 (function); window MAIN (default); smoke yes (module test_mod.py)"
    assert got["test_in_class"] == "column KEYS (module test_mod.py); window SPLASH (class TestSplash); smoke yes (module test_mod.py)"
    assert got["test_override"] == "column FOCUS (function); window MAIN (function); smoke no (function)"
    assert got["test_module_default"].startswith("column KEYS (module test_mod.py)")
    assert got["test_deep"] == "column SPLASH_CENTRED (folder splash/deep/); window SPLASH (folder splash/); smoke no (default)"


def test_smoke_column_and_window_select(tree):
    names = lambda *a: set(listing(tree, *a))
    assert names("-m", "smoke") == {"test_func", "test_in_class", "test_module_default"}
    assert names("--ui-column", "f12,keys") == {"test_func", "test_in_class", "test_module_default"}
    assert names("--ui-window", "splash") == {"test_in_class", "test_deep"}
    assert names("--ui-column", "FOCUS", "--ui-window", "main") == {"test_override"}


def test_a_bad_folder_default_stops_collection_naming_the_folder(tree):
    (tree.path / "splash" / "conftest.py").write_text("from oolite_ui_test_framework.markers import ui_test\nui_defaults = ui_test(window='splash')\n")
    r = tree.runpytest("--collect-only", "-q")
    assert r.ret != 0 and "folder splash/: window must be a Window member" in r.stdout.str() + r.stderr.str()


def test_a_wrong_filter_name_stops_the_run(tree):
    r = tree.runpytest("--collect-only", "-q", "--ui-column", "nope")
    assert r.ret == pytest.ExitCode.USAGE_ERROR and "SPLASH_NO_TITLE_BAR" in r.stderr.str()


GAME = '''
import pytest
from oolite_ui_test_framework import pass_fail
from oolite_ui_test_framework.markers import Column, Window, smoke, ui_test
from oolite_ui_test_framework.pytest_helpers import enforce

pytestmark = smoke()

@ui_test(Column.SPLASH_CENTRED)
def test_wrong_window(case):
    enforce(pass_fail.check_splash_centred({"splash_centred": "1"}))

@ui_test(Column.SPLASH_CENTRED, window=Window.SPLASH)
def test_right_window(case):
    enforce(pass_fail.check_splash_centred({"splash_centred": "1"}))

@ui_test(Column.TITLE_BAR, window=[Window.SPLASH, Window.MAIN])
def test_two_windows_untagged(case):
    enforce(("passed", ""))

@ui_test(Column.TITLE_BAR, window=[Window.SPLASH, Window.MAIN])
def test_two_windows_tagged(case):
    enforce(("passed", ""), window=Window.SPLASH)

def test_plain_assert(case):
    assert True
'''


def test_enforce_holds_the_window_rule_and_the_test_lines_carry_column_and_window(pytester, tmp_path):
    pytester.makeconftest(CONFTEST % ROOT)
    pytester.makepyfile(test_game=GAME)
    app = tmp_path / "Oolite.AppImage"; app.write_text("x"); raw = tmp_path / "out.raw"
    r = pytester.runpytest("--ui-env", "marco", "--ui-runs", "1", "--ui-app=%s" % app, "--ui-raw=%s" % raw, "-p", "no:randomly")
    out = r.stdout.str()
    assert "UI MARKER: test_wrong_window measured the splash but declares Window.MAIN (from default): set window=Window.SPLASH" in out
    assert "UI MARKER: test_two_windows_untagged declares Window.SPLASH and Window.MAIN, so each check must say which" in out
    r.assert_outcomes(passed=3, failed=2)
    lines = {re.search(r"test=(\w+)", l).group(1): l for l in raw.read_text().splitlines() if l.startswith("TEST ")}
    assert "column=splash_centred window=splash outcome=passed" in lines["test_right_window"]
    assert "column=title_bar window=splash outcome=passed" in lines["test_two_windows_tagged"]   # the window measured, not both declared
    assert "column=unclassified window=main outcome=passed" in lines["test_plain_assert"]       # nothing tagged: the declared window
