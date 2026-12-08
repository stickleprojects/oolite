"""Where a UI test shows in the desktop matrix (#109): its column, the window(s) it measures, and whether it is part of the smoke test.

    from oolite_ui_test_framework.markers import Column, Window, smoke, ui_test

    @smoke(Column.F12)                                       # window defaults to the game window (Window.MAIN)
    def test_f12_toggle(fresh_game): ...

    @smoke(Column.SPLASH_CENTRED, window=Window.SPLASH)
    def test_splash_centred(launched_game): ...

    @ui_test(Column.KEYS)                                    # a column, but not part of the smoke test
    def test_pause_key(app): ...

The same decorator on a class, as a module's `pytestmark`, or as `ui_defaults = smoke(...)` in a folder's conftest.py sets the
defaults for every test in it. The closest setting wins, argument by argument: function, class, module, the nearest folder, then its
parent folders. A test with no column goes in the UNCLASSIFIED column; a test with no window is taken to measure the game window.

The values are slugs with no spaces (they are written into the raw files' TEST lines); `.group` and `.label` are the two header rows of the matrix.
This module needs no pytest until a decorator is used, so the report can read the enums on a host without pytest."""
from dataclasses import dataclass, field
from enum import StrEnum


class Column(StrEnum):
    """A column of the desktop matrix. Definition order is column order, which follows the game: the start-up checks, then the splash,
    then the game window. A new column is one member here plus its group, label and description below."""
    PRECONDITIONS = "preconditions"
    LAUNCH = "launch"
    RENDERS = "renders"
    SPLASH_NO_TITLE_BAR = "splash_no_title_bar"
    SPLASH_CENTRED = "splash_centred"
    TITLE_BAR = "title_bar"
    GAME_CENTRED = "game_centred"
    FOCUS = "focus"
    SAVED_SIZE = "saved_size"
    KEYS = "keys"
    CLICK = "click"
    F12 = "f12"
    F12_LARGER_THAN_SCREEN = "f12_larger_than_screen"
    UNCLASSIFIED = "unclassified"

    @property
    def group(self):
        """The heading over a run of columns in the matrix: start, splash, game window or other."""
        return COLUMN_GROUPS[self]

    @property
    def label(self):
        """The short name under the group heading, e.g. 'centred' (under 'splash')."""
        return COLUMN_LABELS[self]

    @property
    def full_name(self):
        """Group and label, for text outside the table: 'splash centred', 'game window F12 big'."""
        return self.label if self.group in ("start", "other") else "%s %s" % (self.group, self.label)

    @property
    def description(self):
        return COLUMN_DESCRIPTIONS[self]


class Window(StrEnum):
    """A window of the game a check measures."""
    SPLASH = "splash"
    MAIN = "main"

    @property
    def label(self):
        return WINDOW_LABELS[self]


COLUMN_GROUPS = {Column.PRECONDITIONS: "start", Column.LAUNCH: "start", Column.RENDERS: "start",
                 Column.SPLASH_NO_TITLE_BAR: "splash", Column.SPLASH_CENTRED: "splash",
                 **{c: "game window" for c in (Column.TITLE_BAR, Column.GAME_CENTRED, Column.FOCUS, Column.SAVED_SIZE, Column.KEYS,
                                               Column.CLICK, Column.F12, Column.F12_LARGER_THAN_SCREEN)},
                 Column.UNCLASSIFIED: "other"}
COLUMN_LABELS = {Column.PRECONDITIONS: "prereqs", Column.LAUNCH: "launch", Column.RENDERS: "renders",
                 Column.SPLASH_NO_TITLE_BAR: "no title bar", Column.SPLASH_CENTRED: "centred",
                 Column.TITLE_BAR: "title bar", Column.GAME_CENTRED: "centred", Column.FOCUS: "focus", Column.SAVED_SIZE: "size",
                 Column.KEYS: "keys", Column.CLICK: "click", Column.F12: "F12", Column.F12_LARGER_THAN_SCREEN: "F12 big",
                 Column.UNCLASSIFIED: "other"}
# Short labels keep the table narrow; what each column checks is said once, under the table.
COLUMN_DESCRIPTIONS = {Column.SPLASH_NO_TITLE_BAR: "the splash has no title bar", Column.TITLE_BAR: "the game window has a title bar",
                       Column.FOCUS: "the game window gets keyboard focus", Column.SPLASH_CENTRED: "the splash is centred",
                       Column.GAME_CENTRED: "the game window is centred", Column.KEYS: "the title menu responds to keys",
                       Column.CLICK: "a title menu item can be clicked", Column.F12: "full screen and back",
                       Column.F12_LARGER_THAN_SCREEN: "F12 with a saved window larger than the screen",
                       Column.SAVED_SIZE: "the saved window size is restored", Column.RENDERS: "the game draws its title screen",
                       Column.LAUNCH: "the AppImage runs and the game starts", Column.PRECONDITIONS: "the test tools work in this environment",
                       Column.UNCLASSIFIED: "tests that name no column"}
WINDOW_LABELS = {Window.SPLASH: "splash", Window.MAIN: "game window"}
assert set(COLUMN_LABELS) == set(Column) == set(COLUMN_DESCRIPTIONS) == set(COLUMN_GROUPS) and set(WINDOW_LABELS) == set(Window), "every Column and Window member needs a label"

MARK = "ui"
ARGS = ("column", "window", "smoke")
DEFAULTS = {"column": Column.UNCLASSIFIED, "window": (Window.MAIN,), "smoke": False}


def ui_test(column=None, window=None, smoke=None):
    """The general marker: any argument left out is taken from the class, module or folder around the test (see the module doc).
    window: a Window, or a list of them ([] = the test measures no window, e.g. a precondition)."""
    import pytest
    kw = {k: v for k, v in (("column", column), ("window", window), ("smoke", smoke)) if v is not None}
    return getattr(pytest.mark, MARK)(**kw)


def smoke(column=None, window=None):
    """ui_test(..., smoke=True): the test is part of the smoke test (`-m smoke`, #108)."""
    return ui_test(column, window, smoke=True)


class MarkerError(ValueError):
    pass


def parse_column(name):
    """'F12', 'f12', 'F12_LARGER_THAN_SCREEN' or a label -> Column. MarkerError lists the valid names."""
    n = name.strip()
    for c in Column:
        if n.lower() in (c.value, c.name.lower(), c.full_name.lower()): return c
    by_label = [c for c in Column if c.label.lower() == n.lower()]
    if len(by_label) == 1: return by_label[0]   # a short label only when it is unique ('F12 big', not 'centred')
    raise MarkerError("no column called %r; the columns are: %s" % (name, ", ".join(c.name for c in Column)))


def parse_window(name):
    n = name.strip()
    for w in Window:
        if n.lower() in (w.value, w.name.lower(), w.label.lower()): return w
    raise MarkerError("no window called %r; the windows are: %s" % (name, ", ".join(w.name for w in Window)))


def windows_arg(window):
    """A window argument (a Window, or a list or tuple of them) -> tuple of Window, in Window order. MarkerError if it is anything else."""
    items = list(window) if isinstance(window, (list, tuple, set, frozenset)) else [window]
    bad = [w for w in items if not isinstance(w, Window)]
    if bad: raise MarkerError("window must be a Window member or a list of them (Window.%s), not %r"
                              % (", Window.".join(w.name for w in Window), bad[0]))
    return tuple(w for w in Window if w in items)


def check_args(kw, where):
    """The checked arguments of one ui marker: {column: Column, window: (Window, ...), smoke: bool}. MarkerError names `where`."""
    extra = set(kw) - set(ARGS)
    if extra: raise MarkerError("%s: ui marker has unknown argument(s) %s; it takes %s" % (where, ", ".join(sorted(extra)), ", ".join(ARGS)))
    out = {}
    if "column" in kw:
        if not isinstance(kw["column"], Column):
            raise MarkerError("%s: column must be a Column member, not %r; the columns are: Column.%s"
                              % (where, kw["column"], ", Column.".join(c.name for c in Column)))
        out["column"] = kw["column"]
    if "window" in kw:
        try: out["window"] = windows_arg(kw["window"])
        except MarkerError as e: raise MarkerError("%s: %s" % (where, e)) from None
    if "smoke" in kw:
        if not isinstance(kw["smoke"], bool): raise MarkerError("%s: smoke must be True or False, not %r" % (where, kw["smoke"]))
        out["smoke"] = kw["smoke"]
    return out


def marks_of(obj):
    """The ui markers on a function, class or module (its pytestmark), as kwargs dicts."""
    return marks_in(getattr(obj, "pytestmark", []))


def marks_in(pm):
    """The ui markers in a pytestmark value or a conftest's ui_defaults (a mark or a list of them), as kwargs dicts."""
    pm = pm if isinstance(pm, (list, tuple)) else [pm]
    out = []
    for m in pm:
        m = getattr(m, "mark", m)   # a MarkDecorator (ui_defaults, module pytestmark) or a Mark
        if getattr(m, "name", None) == MARK:
            if m.args: raise MarkerError("ui marker takes keyword arguments only (column=..., window=...), got %r" % (m.args,))
            out.append(dict(m.kwargs))
    return out


def merge_level(marks, where):
    """Several ui markers at one level (two decorators): they may not disagree."""
    out = {}
    for kw in marks:
        for k, v in check_args(kw, where).items():
            if k in out and out[k] != v: raise MarkerError("%s: two ui markers set %s differently (%r and %r)" % (where, k, out[k], v))
            out[k] = v
    return out


@dataclass
class UiInfo:
    """A test's resolved column, windows and smoke flag, with where each came from ('function', 'class Foo', 'module', 'folder x/',
    'default'). `measured` collects the windows its checks measured while it runs (enforce)."""
    test: str
    column: Column
    windows: tuple
    smoke: bool
    source: dict
    measured: list = field(default_factory=list)

    def window_text(self, windows=None):
        """For the TEST line: 'main', 'splash,main', or '-' for none."""
        w = self.windows if windows is None else windows
        return ",".join(x.value for x in w) or "-"


def resolve(test, levels):
    """levels: [(where, [kwargs, ...])] closest first (function, class, module, folders). -> UiInfo; MarkerError on a bad value."""
    got, src = {}, {}
    for where, marks in levels:
        for k, v in merge_level(marks, where).items():
            if k not in got: got[k], src[k] = v, where
    for k, v in DEFAULTS.items():
        if k not in got: got[k], src[k] = v, "default"
    return UiInfo(test, got["column"], got["window"], got["smoke"], src)


# ---- the running test, for enforce(): set by the plugin around each test call
_CURRENT = [None]


def set_current(info):
    _CURRENT[0] = info


def current():
    return _CURRENT[0]


def short(test):
    return test[5:] if test.startswith("test_") else test


def check_measured(info, windows):
    """The rule that keeps the windows honest: what a check measured must be what the test declares. windows: tuple of Window, or
    None for an untagged result (allowed only where the test declares exactly one window). -> (windows, '') or (None, the fix)."""
    if windows is None:
        if len(info.windows) == 1: return info.windows, ""
        if not info.windows:
            return None, ("%s declares no window (window=[] from %s) but checks one: tag the check, enforce(..., window=Window.X), and add that "
                          "window to the test's ui marker" % (info.test, info.source["window"]))
        return None, ("%s declares %s, so each check must say which it measured: enforce(..., window=Window.X)"
                      % (info.test, " and ".join("Window." + w.name for w in info.windows)))
    extra = [w for w in windows if w not in info.windows]
    if extra:
        decl = " and ".join("Window." + w.name for w in info.windows) or "no window"
        fix = "window=Window.%s" % extra[0].name if len(extra) == 1 else "window=[%s]" % ", ".join("Window." + w.name for w in extra)
        return None, ("%s measured the %s but declares %s (from %s): set %s in its ui marker (a list if it also measures the others), "
                      "or check the right window" % (info.test, " and the ".join(w.label for w in extra), decl, info.source["window"], fix))
    return windows, ""
