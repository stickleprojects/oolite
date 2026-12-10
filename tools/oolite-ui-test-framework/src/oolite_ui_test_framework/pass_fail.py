"""Test-level outcomes from a launch record. Pure functions: (outcome, reason) with outcome 'passed' | 'failed' | 'skipped'.
The game tests (the tests folder next to the framework) are one line each: they call one of these and enforce() the result with pytest."""
import functools

from . import geometry
from .markers import Window

PASSED, FAILED, SKIPPED = "passed", "failed", "skipped"


class Result(tuple):
    """(outcome, reason), plus .windows: the window(s) the check measured (#109). Compares and unpacks as the plain pair."""
    def __new__(cls, pair, windows=()):
        r = super().__new__(cls, pair); r.windows = tuple(windows); return r


def measures(*windows):
    """Declare the window(s) a check reads: its results carry them, and enforce() fails a test that does not declare them (#109)."""
    def wrap(check):
        check.windows = windows
        @functools.wraps(check)
        def run(*a, **kw): return Result(check(*a, **kw), windows)
        return run
    return wrap


def _v(rec, k):
    v = rec.get(k)
    return None if v in (None, "NA", "") else str(v)


def _flag(rec, key, what):
    if _v(rec, "exited") == "1": return FAILED, "the game window was gone (game exited)"
    v = _v(rec, key)
    if v is None: return SKIPPED, "NOT MEASURABLE: %s cannot be observed in this environment" % what
    return (PASSED, "") if v == "1" else (FAILED, None)


@measures(Window.MAIN)
def check_frame(rec):
    o, why = _flag(rec, "frame", "the window frame")
    return (o, why if why is not None else "no frame: nothing is drawn around the game window (no title bar; under X11 its parent is the root window)")


@measures(Window.MAIN)
def check_focus(rec):
    o, why = _flag(rec, "focus", "keyboard focus")
    return (o, why if why is not None else "the game window is not the active window (no focus)")


@measures(Window.MAIN)
def check_window_centred(rec):
    if _v(rec, "exited") == "1": return FAILED, "the game window was gone (game exited)"
    c = _v(rec, "centred")
    if c is None: return SKIPPED, "NOT MEASURABLE: window position cannot be observed in this environment"
    if c == "1": return PASSED, ""
    return FAILED, "off centre by dx=%s dy=%s (tolerance %s px)" % (_v(rec, "dx"), _v(rec, "dy"), rec.get("tol", geometry.DEFAULT_TOL))


@measures(Window.SPLASH)
def check_splash_centred(rec):
    if _v(rec, "exited") == "1" and _v(rec, "splash_dx") is None: return FAILED, "the game window was gone (game exited)"
    c = _v(rec, "splash_centred")
    if c is None: return SKIPPED, "NOT MEASURABLE: the splash window was not observed"
    if c == "1": return PASSED, ""
    return FAILED, "splash off centre by dx=%s dy=%s (tolerance %s px)" % (_v(rec, "splash_dx"), _v(rec, "splash_dy"), rec.get("tol", geometry.DEFAULT_TOL))


@measures(Window.SPLASH)
def check_splash_has_no_title_bar(rec):
    """The splash window is created borderless (SDL_WINDOW_BORDERLESS), so it must have no title bar (#94, OoliteProject/oolite#793:
    libdecor-rs drew one on it under GNOME Wayland). A drop shadow with equal margins all round (weston) is not a title bar."""
    f = _v(rec, "splash_frame")
    if f is None:
        if _v(rec, "exited") == "1": return FAILED, "the game window was gone (game exited)"
        seen = _v(rec, "startup_sizes")   # what the startup sampler saw (#143)
        mapped = _v(rec, "startup_x_windows")   # and the game windows the X server mapped, which a short splash cannot slip past
        return SKIPPED, ("NOT MEASURABLE: the splash window was not told apart from the game window (no size change seen), or no probe here "
                         "sees its title bar" + ("; window sizes seen (WxH@ms): %s" % seen if seen else "")
                         + ("; game windows the X server mapped (WxH@ms): %s" % mapped if mapped else ""))
    return (PASSED, "") if f == "0" else (FAILED, "the borderless splash window has a title bar")


@measures(Window.MAIN)
def check_f12_toggle(rec, random_placement=False):
    """windowed -> fullscreen -> windowed with F12: the window went to full screen (by the window manager's full-screen state where it is
    known, else by size) and came back windowed, framed, focused and centred. Not centred where the compositor places every new window
    at random (random_placement, weston-native): the window is mapped again after full screen, at a new random place (#53)."""
    if _v(rec, "t_ok") is None: return SKIPPED, "NOT TESTED: toggle not run in this data (no --ui-toggle)"
    if rec.get("t_ok") in (0, "0"):
        if rec.get("t_judged_by") == "state": return FAILED, "F12 did not put the window in full-screen state (%s)" % rec.get("t_method", "key")
        return FAILED, "F12 did not change the window size (%s)" % rec.get("t_method", "key")
    if _v(rec, "t_fs_after") == "1": return FAILED, "the window was still full screen after the second F12"
    crits = (("frame", "t_frame"), ("focus", "t_focus")) + (() if random_placement else (("centred", "t_centred"),))
    bad = [n for n, k in crits if _v(rec, k) == "0"]
    return (FAILED, "after the round trip the window lost: " + ", ".join(bad)) if bad else (PASSED, "")


@measures(Window.MAIN)
def check_saved_size(rec, want, frame=(16, 64), tol=2):
    """The game window opened at the saved windowed size `want` (w, h): its client area within `tol` px, or, where only the outer
    window is known, larger than `want` by at most `frame` (the window manager's borders and title bar)."""
    if _v(rec, "exited") == "1": return FAILED, "the game window was gone (game exited)"
    req = (rec.get("requested_w"), rec.get("requested_h"))
    if None not in req and tuple(map(int, req)) != tuple(want):
        return FAILED, "the game asked for %sx%s, not the saved %dx%d" % (req + tuple(want))
    c = geometry.parse_geom(rec.get("client")) if _v(rec, "client") else None
    o = geometry.parse_geom(rec.get("outer")) if _v(rec, "outer") else None
    if c:
        if abs(c[2] - want[0]) <= tol and abs(c[3] - want[1]) <= tol: return PASSED, ""
        return FAILED, "client area %dx%d, saved size %dx%d" % (c[2], c[3], want[0], want[1])
    if o:
        if 0 <= o[2] - want[0] <= frame[0] and 0 <= o[3] - want[1] <= frame[1]: return PASSED, ""
        return FAILED, "outer window %dx%d, saved size %dx%d (+ up to %dx%d for the frame)" % (o[2], o[3], want[0], want[1], frame[0], frame[1])
    return SKIPPED, "NOT MEASURABLE: window size cannot be observed in this environment"


TESTS = {"test_has_frame": check_frame, "test_gets_focus": check_focus, "test_splash_centred": check_splash_centred,
         "test_splash_has_no_title_bar": check_splash_has_no_title_bar,
         "test_game_window_centred": check_window_centred, "test_f12_toggle": check_f12_toggle}


def case_id(env, run, session=""):
    """readable test id, e.g. 'marco-x11-run3' (the session slug is left out when the env name already ends with it)"""
    slug = {"wayland native": "native"}.get(session.lower(), session.lower().replace(" ", "-")) if session else ""
    parts = [env] + ([slug] if slug and not env.endswith(slug) else []) + ["run%d" % run]
    return "-".join(parts)


def apply_outcomes(rec, outcomes):
    """RESULT-compatible record from a launch record and the pytest outcomes {test: (outcome, reason)}: skipped = NA, failed = 0, passed = 1."""
    out = dict(rec)
    for test, key in (("test_has_frame", "frame"), ("test_gets_focus", "focus"), ("test_game_window_centred", "centred"), ("test_title_menu_is_displayed", "renders"),
                      ("test_splash_has_no_title_bar", "splash_bare"), ("test_splash_centred", "splash_centred")):
        if test in outcomes:
            o = outcomes[test][0]; out[key] = 1 if o == PASSED else 0 if o == FAILED else None
    return out
