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


class WatchDisplay:
    """A display whose tree is root > frame (mutter-x11-frames) > game (oolite), with queued events."""
    def __init__(self, events=()):
        self.game = WinT(0x600002, ("oolite", "oolite")); self.frame = WinT(0x400001, ("mutter-x11-frames", "mutter-x11-frames"), [self.game])
        self.root = WinT(0x1, None, [self.frame]); self.events = list(events); self.closed = self.synced = False
    def screen(self): return type("S", (), {"root": self.root})()
    def sync(self): self.synced = True
    def pending_events(self): return len(self.events)
    def next_event(self): return self.events.pop(0)
    def close(self): self.closed = True


class WinT:
    def __init__(self, wid, cls, children=()): self.id, self.cls, self.children, self.mask = wid, cls, list(children), None
    def get_wm_class(self): return self.cls
    def query_tree(self): return type("T", (), {"children": self.children})()
    def change_attributes(self, event_mask): self.mask = event_mask


def test_the_watch_listens_on_the_game_s_window_and_counts_what_the_x_server_sent_it():
    X = xpointer
    d = WatchDisplay()
    w = xpointer.Watch.start(env={"DISPLAY": ":1"}, display=d)
    assert w.window is d.game and d.game.mask & X.POINTER_MOTION_MASK and d.frame.mask is None
    d.events = [Event(X.ENTER_NOTIFY, d.game), Event(X.MOTION_NOTIFY, d.game, 641, 645), Event(X.MOTION_NOTIFY, d.game, 640, 645),
                Event(X.MOTION_NOTIFY, d.frame, 5, 5)]   # another window's event is not the game's
    assert w.summary() == "X server sent the game's window 2 motion events, the last at (640, 645); 1 enter, 0 leave" and d.closed


def test_no_motion_is_said_plainly_and_no_window_or_x_server_gives_no_watch():
    X = xpointer
    d = WatchDisplay(); w = xpointer.Watch.start(env={"DISPLAY": ":1"}, display=d)
    assert w.summary() == "X server sent the game's window 0 motion events; 0 enter, 0 leave"
    assert xpointer.Watch.start(env={}) is None
    d = WatchDisplay(); d.root.children = []
    assert xpointer.Watch.start(env={"DISPLAY": ":1"}, display=d) is None and d.closed
