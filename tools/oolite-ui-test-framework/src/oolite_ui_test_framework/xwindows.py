"""The windows the X server creates, as it creates them, so that game startup is sampled when a window appears, not only every
`sample` seconds (#143).

The game shows its splash only while it loads, then replaces it with the game window: from the second launch on a desktop that is
under a second (CI run 48480584407: 0.86-1.07 s), and a sampler that looks every half second missed the 768x768 splash in 5 of 10
runs. The X server tells any client that asks (SubstructureNotify on the root) about each top-level window as it is created, with
its size, and each window a window manager reparents into a frame. So the sampler waits on those events: a new window wakes it at
once, and each game window is recorded with its creation size even if it is gone before any sample sees it. Only XWayland and X11
games have X windows; elsewhere there are no events and the sampler keeps its fixed interval."""
import os
import select
import time

# X protocol (X.h): event types and the root event mask, so neither this nor the tests need python-xlib to name them
CREATE_NOTIFY, DESTROY_NOTIFY, MAP_NOTIFY, REPARENT_NOTIFY = 16, 17, 19, 21
SUBSTRUCTURE_NOTIFY_MASK = 1 << 19


class MapWatch:
    """Listen for the top-level windows the X server creates. start(), then wait(seconds) in place of a sleep; windows() lists
    each window of `wm_class` mapped, with its creation size and when it was mapped (ms after start). close() when done."""

    def __init__(self, display, wm_class="oolite", clock=time.monotonic):
        self.display, self.wm_class, self.clock = display, wm_class, clock
        self.t0 = clock(); self.created = {}; self.seen = []   # created: id -> (w, h); seen: [(w, h, ms mapped)] of the game's windows

    @classmethod
    def start(cls, env=None, display=None, wm_class="oolite"):
        """None without an X server or python-xlib. Never raises."""
        env = os.environ if env is None else env
        if not env.get("DISPLAY"): return None
        try:
            if display is None:
                from Xlib import display as xdisplay
                display = xdisplay.Display(env["DISPLAY"])
            display.screen().root.change_attributes(event_mask=SUBSTRUCTURE_NOTIFY_MASK)
            display.sync()
            return cls(display, wm_class)
        except Exception:
            try: display.close()
            except Exception: pass
            return None

    def wait(self, seconds, poll=select.select):
        """Sleep up to `seconds`, returning early (True) when the game's window was created, mapped or reparented: the moment to
        look at it. Never raises; on an X error it just sleeps."""
        end = self.clock() + seconds
        try:
            while True:
                if self._drain(): return True
                left = end - self.clock()
                if left <= 0: return False
                poll([self.display], [], [], left)
        except Exception:
            left = end - self.clock()
            if left > 0: time.sleep(left)
            return False

    def _drain(self):
        hit = False
        while self.display.pending_events():
            e = self.display.next_event()
            ms = int((self.clock() - self.t0) * 1000)
            if e.type == CREATE_NOTIFY and not getattr(e, "override", False):
                self.created[e.window.id] = (e.width, e.height)
            elif e.type in (MAP_NOTIFY, REPARENT_NOTIFY) and e.window.id in self.created:
                # the window has its WM_CLASS by now: SDL sets it before it maps the window, and a window manager reparents on map
                w, h = self.created.pop(e.window.id)
                if self._is_game(e.window): self.seen.append((w, h, ms)); hit = True
            elif e.type == DESTROY_NOTIFY:
                self.created.pop(e.window.id, None)
        return hit

    def _is_game(self, window):
        try: c = window.get_wm_class()
        except Exception: return False
        return bool(c) and self.wm_class in (c[0].lower(), c[1].lower())

    def windows(self):
        """'768x768@640,1280x720@1530': each game window the X server created, with its creation size and when it was mapped."""
        try: self._drain()
        except Exception: pass
        return ",".join("%dx%d@%d" % s for s in self.seen[:8])

    def close(self):
        try: self.display.close()
        except Exception: pass
