"""The running game as seen by a test (page-object style): the App holds the window, screenshots, waiting and key sending;
the screens live in ui/pages/. A scenario-style handle on a running game: launch, wait for a screen, look at it, press keys. Tests read like the steps a person takes.

    def test_title_menu(app):
        menu = app.title_menu.wait_until_displayed().menu
        assert menu.selected_item == "Start New Commander"
        menu.select("View Ship Library")

Driving is by X key and mouse events and the check is on what is actually drawn in the window, so a game that believes it is showing a menu
while the window is blank, frozen or transparent fails here. Waits return as soon as the condition is true (no fixed sleeps)."""
import os
import time

from . import game_log, png, preconditions, render_check, screen, xpointer
from .ui import pages
from .ui.components import crosshair


class ScenarioFailed(AssertionError):
    pass


class NotMeasurable(Exception):
    """The environment cannot grab window contents (e.g. native Wayland): the test is skipped, never failed."""


class App:
    def __init__(self, session, game, shots_dir="", name="shot", poll=0.25, timeout=20.0, clock=time, ocr=None):
        self.session, self.game, self.shots_dir, self.name = session, game, shots_dir, name
        self.poll, self.timeout, self.clock, self.ocr = poll, timeout, clock, ocr
        self.last = None; self._n = 0

    # ---- pages (one per game screen, see ui/pages/)
    @property
    def title_menu(self):
        return pages.TitleMenuPage(self)

    # ---- looking
    def _grab(self):
        b = self.session.backend; grab = getattr(b, "grab", None)
        if grab is None: raise NotMeasurable("no screenshot support in this environment")
        w = self.session.window_id()
        return screen.Shot.from_grab(grab(w)) if w else None

    def screenshot(self, label=None):
        """The window as drawn now (None while there is no window). Saved as PNG when a shots directory is set."""
        s = self._grab()
        if s is not None:
            self.last = s
            if self.shots_dir and label:
                os.makedirs(self.shots_dir, exist_ok=True)
                png.write_png(os.path.join(self.shots_dir, "%s-%s.png" % (self.name, label)), s.w, s.h, s.rgb)
        return s

    def describe(self):
        """What the last screenshot looked like, for failure messages."""
        s = self.last
        if s is None: return "no game window was found"
        a = render_check.analyse(s.rgb, s.w, s.h)
        return "the window looks %s (colours=%s, std=%s)" % (a["verdict"], a["colours"], a["std"])

    # ---- waiting
    def wait_until(self, cond, what, timeout=None):
        """Poll cond() until it is true; fail with `what` and the last screen description after the timeout. Returns the seconds it took."""
        t0 = self.clock.monotonic(); limit = self.timeout if timeout is None else timeout
        while True:
            if cond(): return self.clock.monotonic() - t0
            if self.game.proc is not None and self.game.proc.poll() is not None: raise ScenarioFailed("the game exited while waiting for: %s" % what)
            if self.clock.monotonic() - t0 >= limit: raise ScenarioFailed("timed out after %.0f s waiting for: %s (%s)" % (limit, what, self.describe()))
            self.clock.sleep(self.poll)

    # ---- driving
    def send_keys(self, *keys, gap=0.3):
        # no target window: the key goes through XTEST to whatever has keyboard focus, like a real keypress (a window without focus gets nothing)
        for k in keys:
            self.session.send_key(k); self.clock.sleep(gap)

    GAME_KEY_REPEAT = 0.2   # the game moves a menu again after a key has been down this long
    LONGEST_TAP = 1.3       # taps are tried up to this long even past slow_cap: one look can take longer than slow_cap (GNOME, #45)

    def press_until(self, key, cond, cap=3.0, poll=0.02, tap=0.08, slow_cap=8.0):
        """Hold `key` down until cond() is true, looking while it is down, then release it at once; at most `cap` seconds. The game moves a
        menu once per frame while a key is down (its own repeat is 0.2 s, shorter than a software-rendered frame), so a fixed hold moved
        0 rows or several depending on the frame rate. That needs a look quicker than the game's repeat: where one look takes longer
        (native KWin grabs through D-Bus, 0.5-1.4 s) the key stayed down through several repeats and the highlight ran past the row and
        wrapped round. There the key is tapped and looked at after each tap, for up to `slow_cap` seconds. A tap shorter than one frame
        is never seen (down and up arrive in the same frame: a 3836x1053 window under sway, #42), so each tap the game ignored is held
        twice as long as the one before, starting at `tap` seconds. The tap that worked is remembered for the next press: how long it has
        to be depends on the frame time (window size, software rendering, machine load), not on the window manager, so it is measured
        rather than configured. Taps go on doubling up to LONGEST_TAP even when `slow_cap` has run out: under GNOME one look took
        longer than slow_cap, so only the first 0.08 s tap was ever tried, and at GNOME's 2 frames a second the game never saw it (#45).
        Returns whether cond() became true."""
        t0 = self.clock.monotonic()
        if cond(): return True
        if self.clock.monotonic() - t0 > self.GAME_KEY_REPEAT / 2:
            tap = max(tap, getattr(self, "_tap", 0))
            while self.clock.monotonic() - t0 < slow_cap or tap <= self.LONGEST_TAP:
                self.session.key_down(key)
                try: self.clock.sleep(tap)
                finally: self.session.key_up(key)
                if cond(): self._tap = tap; return True
                tap *= 2
            return False
        self.session.key_down(key)
        try:
            while True:
                if cond(): return True
                if self.clock.monotonic() - t0 >= cap: return False
                self.clock.sleep(poll)
        finally:
            self.session.key_up(key)

    def can_click(self):
        return getattr(self.session, "mouse_ok", lambda: False)()

    def click_until(self, x, y, cond, cap=3.0, settle=0.5, poll=0.02):
        """Point at (x, y) in window pixels and hold button 1 until cond() is true, then release it; at most `cap` seconds. The game reads the
        mouse once per frame like the keys, and works out which row is under the pointer when it draws, so the pointer is left there for
        `settle` seconds before the press. A held click does not repeat (unlike a key), so holding it for several frames is harmless.
        Returns whether cond() became true. Fails as PRECONDITION window_size_as_requested in a window not the size the game asked for.
        The click is always made, and judged only by cond(): the game's crosshair and the pointer's hops are diagnostics. Only a click
        that did not work, after a pointer the game's crosshair never followed, fails as PRECONDITION pointer_reaches_game (#128: the
        test once stopped before clicking when the pointer had not needed to move, and the game had drawn no crosshair for it)."""
        self._check_window_size()
        watch = xpointer.Watch.start()   # the motion the X server sends the game's window during the moves (#128); None without X
        mark = game_log.out_log_size(self.game)   # and what SDL in the game got (SDL_EVENT_LOGGING in the GNOME stages cells)
        away = self._away_from(x, y)
        try:
            # From the second run in one desktop session the pointer is already on the target, left there by the run before, so the
            # click would prove nothing about motion (CI run 48480584407: SDL got no motion in runs 2-10). Start from the window
            # centre, inside the window so no window manager moves the focus.
            if away: self.session.mouse_move(*away)
            self.session.mouse_move(x + 1, y); self.session.mouse_move(x, y)     # two moves: the game ignores the first motion after it warps the pointer
            self.clock.sleep(settle)
        finally:
            sent = "; ".join(filter(None, [watch.summary() if watch else "", game_log.sdl_motion_since(self.game, mark)]))
        self._log_pointer(x, y, sent)
        lost = self._pointer_not_followed(x, y, sent)   # a diagnosis, never a verdict on its own
        t0 = self.clock.monotonic(); ok = False
        self.session.mouse_down()
        try:
            while True:
                if cond(): ok = True; break
                if self.clock.monotonic() - t0 >= cap: break
                self.clock.sleep(poll)
        finally:
            self.session.mouse_up()
        if not ok and lost: preconditions.check("pointer_reaches_game", lost)
        return ok

    def _away_from(self, x, y):
        """The game window's centre, where a click's pointer starts so that it always travels (#128); None when that is (x, y) itself,
        or without a screenshot to size the window by."""
        s = self.last or self.screenshot()
        if s is None: return None
        c = (s.w // 2, s.h // 2)
        return None if c == (x, y) else c

    def _pointer_not_followed(self, x, y, sent="", tries=3, wait=0.5):
        """Why the game's crosshair is still at the window centre after the pointer moved to (x, y), with where the pointer got to on
        the way (#128); None when it followed, or without a screenshot. Looks `tries` times `wait` seconds apart (a slow frame may not
        show the move yet)."""
        reason = None
        for i in range(tries):
            s = self.screenshot()
            if s is None: return None
            centre = (s.w // 2, s.h // 2)
            reason = preconditions.pointer_reaches_game(crosshair.at(s, x, y), crosshair.at(s, *centre), (x, y), centre)
            if reason is None: return None
            if i < tries - 1: self.clock.sleep(wait)
        seen = "; ".join(filter(None, [xpointer.view(), sent]))   # did the pointer get past GNOME Shell, and was the game sent it? (#128)
        return reason + (" [%s]" % seen if seen else "")

    def _log_pointer(self, x, y, sent=""):
        """With UITEST_POINTER_LOG set (the GNOME stages cells), log where the X server has the pointer at every click and the
        motion it sent the game's window (`sent`, xpointer.Watch), beside uitest-shellinput's log of where GNOME Shell put it (#128).
        Never fails the click."""
        path = os.environ.get("UITEST_POINTER_LOG")
        if not path: return
        seen = "; ".join(filter(None, [xpointer.view(), sent])) or "no X server"
        try:
            with open(path, "a") as f: f.write("%s click at (%d, %d) in the game window: %s\n" % (time.strftime("%H:%M:%S", time.gmtime()), x, y, seen))
        except OSError: pass

    def _check_window_size(self):
        """The game maps the pointer with the window size it asked for, so a window the window manager resized gets clicks in the wrong place (#42)."""
        req = next((r for r in (preconditions.requested_window(t) for n, t in game_log.texts(self.game) if n == "Latest.log") if r), None)
        if req is None: return
        s = self.last or self.screenshot()
        preconditions.check("window_size_as_requested", preconditions.window_size_as_requested(req, s and (s.w, s.h)))

    def keys_received(self, flush=2.5):
        """How many key presses the game has logged so far (scenarios.add_key_logging turns that on), after waiting `flush` seconds: the game
        writes its log at most every 2 s. None when there is no game log to read."""
        if not getattr(self.game, "dir", None): return None
        self.clock.sleep(flush)
        return game_log.keydowns(self.game)
