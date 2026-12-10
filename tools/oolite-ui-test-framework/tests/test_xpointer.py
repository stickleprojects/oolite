"""xpointer (#128): where the X server has the pointer, for the diagnostics of a click that never reached the game. Fake X objects."""
from oolite_ui_test_framework import xpointer


class Win:
    def __init__(self, wid, cls=None, child=None): self.id, self.cls, self.child = wid, cls, child
    def get_wm_class(self): return ("oolite", self.cls) if self.cls else None
    def query_pointer(self): return type("Q", (), {"child": self.child, "root_x": 0, "root_y": 0})()


class Display:
    def __init__(self, child, x=960, y=841): self.child, self.x, self.y, self.closed = child, x, y, False
    def screen(self): return type("S", (), {"root": type("R", (), {"query_pointer": lambda r: type("Q", (), {"child": self.child, "root_x": self.x, "root_y": self.y})()})()})()
    def close(self): self.closed = True


def test_no_x_server_says_nothing():
    assert xpointer.view(env={}) == ""


def test_the_window_under_the_pointer_is_the_first_with_a_class_from_the_root_down():
    d = Display(Win(0x400001, None, Win(0x400002, "Oolite")))   # a frame with no class, the game's window inside it
    assert xpointer.view(d, {"DISPLAY": ":1"}) == "X server: pointer at (960, 841), over Oolite" and d.closed
    # mutter frames an X client in a named window of its own: the game inside it is what the pointer is over (seen in CI, #128)
    assert xpointer.view(Display(Win(0x400001, "mutter-x11-frames", Win(0x600002, "oolite"))), {"DISPLAY": ":1"}).endswith("over oolite")
    assert xpointer.view(Display(Win(0x400001)), {"DISPLAY": ":1"}) == "X server: pointer at (960, 841), over an unnamed window 0x400001"
    assert xpointer.view(Display(None, 0, 0), {"DISPLAY": ":1"}) == "X server: pointer at (0, 0), over no window (the root)"


def test_an_x_error_is_reported_not_raised():
    class Broken(Display):
        def screen(self): raise RuntimeError("connection lost")
    assert xpointer.view(Broken(None), {"DISPLAY": ":1"}) == "X server: unknown (connection lost)"


class Event:
    def __init__(self, type_, window, x=0, y=0): self.type, self.window, self.event_x, self.event_y = type_, window, x, y


class XIEvent:
    """An XI2 GenericEvent as python-xlib gives it: motion decoded (data.event_x), enter and leave left as bytes."""
    def __init__(self, evtype, x=0, y=0, extension=131):
        self.type, self.extension, self.evtype = xpointer.GENERIC_EVENT, extension, evtype
        self.data = type("D", (), {"event_x": float(x), "event_y": float(y)})() if evtype == xpointer.XI_MOTION else b"\0" * 20


class WatchDisplay:
    """A display whose tree is root > frame (mutter-x11-frames) > game (oolite), with queued events; xi2=False: no XInputExtension."""
    def __init__(self, events=(), xi2=True):
        self.game = WinT(0x600002, ("oolite", "oolite")); self.frame = WinT(0x400001, ("mutter-x11-frames", "mutter-x11-frames"), [self.game])
        self.root = WinT(0x1, None, [self.frame]); self.events = list(events); self.closed = self.synced = False
        self.xi2, self.xi2_version_asked = xi2, False
        self.game.pid = 4242
    def intern_atom(self, name): return 301 if name == "_NET_WM_PID" else 0
    def screen(self): return type("S", (), {"root": self.root})()
    def query_extension(self, name): return type("E", (), {"present": self.xi2, "major_opcode": 131})() if name == "XInputExtension" else None
    def xi_query_version(self, major, minor): self.xi2_version_asked = (major, minor)
    def sync(self): self.synced = True
    def pending_events(self): return len(self.events)
    def next_event(self): return self.events.pop(0)
    def close(self): self.closed = True


class WinT:
    def __init__(self, wid, cls, children=()): self.id, self.cls, self.children, self.mask, self.xi_masks = wid, cls, list(children), None, None
    def get_wm_class(self): return self.cls
    def query_tree(self): return type("T", (), {"children": self.children})()
    def change_attributes(self, event_mask): self.mask = event_mask
    def xinput_select_events(self, masks): self.xi_masks = masks
    def get_full_property(self, atom, type_):
        pid = getattr(self, "pid", None)
        return type("P", (), {"value": [pid]})() if atom == 301 and pid else None


import pytest

REAL_GAME_USES_XI2 = xpointer.game_uses_xi2   # the fixture below replaces it for the Watch tests


@pytest.fixture(autouse=True)
def game_loaded_sdl3(monkeypatch):
    """The fake game's process has loaded SDL3, unless a test says otherwise."""
    monkeypatch.setattr(xpointer, "game_uses_xi2", lambda display, window: None)
    monkeypatch.setattr(xpointer, "_query_version", lambda display, opcode, major, minor: display.xi_query_version(major, minor))


def test_the_watch_listens_on_the_game_s_window_for_xi2_and_core_events_and_counts_them():
    X = xpointer
    d = WatchDisplay()
    w = xpointer.Watch.start(env={"DISPLAY": ":1"}, display=d)
    assert w.window is d.game and d.game.mask & X.POINTER_MOTION_MASK and d.frame.mask is None
    assert d.xi2_version_asked == (2, 2) and d.game.xi_masks == [(X.XI_ALL_MASTER_DEVICES, X.XI_MOTION_MASK | X.XI_ENTER_MASK | X.XI_LEAVE_MASK)]
    d.events = [XIEvent(X.XI_ENTER), XIEvent(X.XI_MOTION, 641, 645), XIEvent(X.XI_MOTION, 640, 645),
                XIEvent(X.XI_MOTION, 1, 1, extension=99),   # another extension's generic event is not the game's
                Event(X.MOTION_NOTIFY, d.frame, 5, 5)]   # another window's core event is not the game's
    assert w.summary() == ("X server got 0 raw pointer motion events; it sent the game's window 2 XI2 motion events, the last at"
                           " (640, 645), and 0 core ones; 1 enter, 0 leave")
    assert d.closed


def test_raw_motion_on_the_root_says_whether_the_x_server_got_the_motion_at_all():
    X = xpointer
    d = WatchDisplay(); w = xpointer.Watch.start(env={"DISPLAY": ":1"}, display=d)
    assert d.root.xi_masks == [(X.XI_ALL_MASTER_DEVICES, X.XI_RAW_MOTION_MASK)]   # the master pointer's: one event per move
    d.events = [XIEvent(X.XI_RAW_MOTION), XIEvent(X.XI_RAW_MOTION)]   # moved, but the game's window was sent nothing (a grab?)
    assert w.summary().startswith("X server got 2 raw pointer motion events; it sent the game's window 0 XI2 motion events, and 0 core")


def test_core_events_are_counted_too_and_without_xi2_the_summary_says_why():
    X = xpointer
    d = WatchDisplay(); w = xpointer.Watch.start(env={"DISPLAY": ":1"}, display=d)
    d.events = [Event(X.ENTER_NOTIFY, d.game), Event(X.MOTION_NOTIFY, d.game, 640, 645)]
    assert w.summary().endswith("it sent the game's window 0 XI2 motion events, the last at (640, 645), and 1 core one; 1 enter, 0 leave")
    d = WatchDisplay(xi2=False); w = xpointer.Watch.start(env={"DISPLAY": ":1"}, display=d)
    assert d.game.xi_masks is None and d.root.xi_masks is None
    d.events = [Event(X.MOTION_NOTIFY, d.game, 640, 645)]
    assert w.summary() == ("X server sent the game's window 1 core motion event, the last at (640, 645); 0 enter, 0 leave"
                           " (no XI2: the X server has no XInputExtension)")


def test_no_motion_is_said_plainly_and_no_window_or_x_server_gives_no_watch():
    d = WatchDisplay(); w = xpointer.Watch.start(env={"DISPLAY": ":1"}, display=d)
    assert w.summary() == ("X server got 0 raw pointer motion events; it sent the game's window 0 XI2 motion events, and 0 core ones;"
                           " 0 enter, 0 leave")
    assert xpointer.Watch.start(env={}) is None
    d = WatchDisplay(); d.root.children = []
    assert xpointer.Watch.start(env={"DISPLAY": ":1"}, display=d) is None and d.closed


def test_a_game_without_sdl3_gets_no_xi2_listener_which_would_take_its_core_events(monkeypatch):
    monkeypatch.setattr(xpointer, "game_uses_xi2", lambda display, window: "the game (pid 4242) has not loaded libSDL3")
    d = WatchDisplay(); w = xpointer.Watch.start(env={"DISPLAY": ":1"}, display=d)
    assert d.game.xi_masks is None and d.game.mask & xpointer.POINTER_MOTION_MASK
    assert d.root.xi_masks is not None   # raw motion takes nothing from any client, so it is asked for anyway
    assert w.summary() == ("X server got 0 raw pointer motion events; it sent the game's window 0 core motion events; 0 enter, 0 leave"
                           " (no XI2 on the game's window: the game (pid 4242) has not loaded libSDL3)")


def test_game_uses_xi2_reads_the_game_s_loaded_libraries(tmp_path):
    d = WatchDisplay(); (tmp_path / "4242").mkdir()
    maps = tmp_path / "4242" / "maps"
    maps.write_text("7f00-7f01 r-xp 0 00:00 1 /tmp/.mount_OolitX/lib/libSDL3.so.0.4.22\n")
    assert REAL_GAME_USES_XI2(d, d.game, proc=str(tmp_path)) is None
    maps.write_text("7f00-7f01 r-xp 0 00:00 1 /usr/lib/libSDL2-2.0.so.0\n")
    assert REAL_GAME_USES_XI2(d, d.game, proc=str(tmp_path)) == "the game (pid 4242) has not loaded libSDL3"
    d.game.pid = None
    assert REAL_GAME_USES_XI2(d, d.game, proc=str(tmp_path)) == "the game's window has no _NET_WM_PID"
    d.game.pid = 99
    assert REAL_GAME_USES_XI2(d, d.game, proc=str(tmp_path)).startswith("cannot tell whether the game uses XI2 (")
