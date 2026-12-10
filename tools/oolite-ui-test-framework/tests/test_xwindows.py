"""xwindows (#143): the game windows the X server maps, as it maps them, so a short splash is not missed. Fake X objects."""
from oolite_ui_test_framework import xwindows as X


class Win:
    def __init__(self, wid, cls=None): self.id, self.cls = wid, cls
    def get_wm_class(self): return (self.cls, self.cls) if self.cls else None


class Ev:
    def __init__(self, type_, window, width=0, height=0, override=False):
        self.type, self.window, self.width, self.height, self.override = type_, window, width, height, override


class Clock:
    def __init__(self): self.t = 0.0
    def __call__(self): return self.t


class Display:
    def __init__(self, clock): self.clock, self.queue, self.closed = clock, [], False   # queue: [(time, event)]
    def pending_events(self): return sum(1 for t, _ in self.queue if t <= self.clock.t)
    def next_event(self):
        i = next(i for i, (t, _) in enumerate(self.queue) if t <= self.clock.t); return self.queue.pop(i)[1]
    def close(self): self.closed = True


def watch(events):
    clk = Clock(); d = Display(clk); d.queue = list(events)
    def poll(r, w, x, timeout):   # select(): jump to the next event, or to the timeout
        nxt = [t for t, _ in d.queue if t > clk.t]
        clk.t = min([clk.t + timeout] + nxt)
    return X.MapWatch(d, clock=clk), clk, poll


def test_a_game_window_s_map_wakes_the_wait_and_is_recorded_with_its_creation_size():
    splash, game, other = Win(1, "oolite"), Win(2, "oolite"), Win(3, "gnome-shell")
    w, clk, poll = watch([(0.2, Ev(X.CREATE_NOTIFY, splash, 768, 768)), (0.3, Ev(X.REPARENT_NOTIFY, splash)),   # mutter frames it on map
                          (0.25, Ev(X.CREATE_NOTIFY, other, 10, 10)), (0.26, Ev(X.MAP_NOTIFY, other)),       # not the game's
                          (0.8, Ev(X.CREATE_NOTIFY, game, 1280, 720)), (0.9, Ev(X.MAP_NOTIFY, game))])        # no reparenting WM
    assert w.wait(0.5, poll=poll) is True and clk.t == 0.3            # woke at the splash's map, not at 0.5 s
    assert w.wait(0.5, poll=poll) is False and clk.t == 0.8           # nothing of the game's mapped: a full wait
    assert w.wait(0.5, poll=poll) is True and abs(clk.t - 0.9) < 1e-9
    assert w.windows() == "768x768@300,1280x720@900"


def test_override_redirect_and_destroyed_windows_are_not_the_game_s():
    menu, gone = Win(4, "oolite"), Win(5, "oolite")
    w, clk, poll = watch([(0.1, Ev(X.CREATE_NOTIFY, menu, 50, 50, override=True)), (0.1, Ev(X.MAP_NOTIFY, menu)),
                          (0.2, Ev(X.CREATE_NOTIFY, gone, 768, 768)), (0.3, Ev(X.DESTROY_NOTIFY, gone)), (0.4, Ev(X.MAP_NOTIFY, gone))])
    assert w.wait(1.0, poll=poll) is False and w.windows() == ""


def test_no_x_server_gives_no_watch_and_an_x_error_just_sleeps(monkeypatch):
    assert X.MapWatch.start(env={}) is None
    class Broken:
        def screen(self): raise RuntimeError("connection refused")
        def close(self): self.closed = True
    b = Broken(); assert X.MapWatch.start(env={"DISPLAY": ":1"}, display=b) is None and b.closed
    w, clk, poll = watch([])
    def boom(): raise OSError("connection lost")
    w.display.pending_events = boom
    slept = []; monkeypatch.setattr(X.time, "sleep", slept.append)
    assert w.wait(0.5, poll=poll) is False and slept == [0.5]
