"""Where the X server has the pointer, for the diagnostics of a click whose pointer never reached the game (#128).

On a desktop whose game runs on XWayland, GNOME Shell can say where it moved its pointer (uitest-shellinput logs it), but not
whether XWayland passed it on. This asks the X server itself (python-xlib, the DISPLAY the game uses): the pointer's position and
the window under it (view), and the pointer events it sends the game's window while a click's pointer moves (Watch). No screenshot
is taken."""
import os

# X protocol constants (X.h), so neither the events nor the tests need python-xlib to name them
MOTION_NOTIFY, ENTER_NOTIFY, LEAVE_NOTIFY = 6, 7, 8
ENTER_WINDOW_MASK, LEAVE_WINDOW_MASK, POINTER_MOTION_MASK = 1 << 4, 1 << 5, 1 << 6

DEPTH = 5   # how far to look down from the root under the pointer (a frame, then the client window inside it)


def _wm_class(w):
    try:
        c = w.get_wm_class()
        return c[1] if c else None
    except Exception:
        return None


def view(display=None, env=None):
    """'X server: pointer at (X, Y), over CLASS' (the innermost window with WM_CLASS under the pointer: the game's window, not the
    frame mutter puts round it, mutter-x11-frames, which is named too), or why it cannot tell; '' where there is no X server (no DISPLAY). Never raises: it only adds to a log line or a failure reason."""
    env = os.environ if env is None else env
    if not env.get("DISPLAY"): return ""
    if display is None:
        try: from Xlib import display as xdisplay
        except ImportError: return "X server: unknown (python-xlib is not installed)"
        try: display = xdisplay.Display(env["DISPLAY"])
        except Exception as e: return "X server: unknown (cannot open %s: %s)" % (env["DISPLAY"], e)
    try:
        q = display.screen().root.query_pointer()
        pos, w, over = (q.root_x, q.root_y), q.child, None
        for _ in range(DEPTH):
            if not w: break
            over = _wm_class(w) or over
            w = w.query_pointer().child
        where = over or ("an unnamed window %#x" % q.child.id if q.child else "no window (the root)")
        return "X server: pointer at (%d, %d), over %s" % (pos[0], pos[1], where)
    except Exception as e:
        return "X server: unknown (%s)" % e
    finally:
        try: display.close()
        except Exception: pass


def _find(window, wm_class, depth=3):
    """The first window from `window` down (breadth first, `depth` levels) whose WM_CLASS instance or class is wm_class, or None."""
    level = [window]
    for _ in range(depth + 1):
        nxt = []
        for w in level:
            try: c = w.get_wm_class()
            except Exception: c = None
            if c and wm_class in (c[0].lower(), c[1].lower()): return w
            try: nxt += list(w.query_tree().children)
            except Exception: pass
        level = nxt
    return None


class Watch:
    """The pointer events the X server sends to the game's window while a click's pointer moves (#128: in a failed run GNOME Shell and
    the X server both had the pointer over the game, and the game did not follow it). X lets any client select pointer motion on any
    window, so this sees the motion the game is sent, from its own connection. start() before the moves, summary() after them."""

    def __init__(self, display, window):
        self.display, self.window = display, window

    @classmethod
    def start(cls, wm_class="oolite", env=None, display=None):
        """Listen on the window with this WM_CLASS; None where there is no X server, no python-xlib or no such window. Never raises."""
        env = os.environ if env is None else env
        if not env.get("DISPLAY"): return None
        if display is None:
            try:
                from Xlib import display as xdisplay
                display = xdisplay.Display(env["DISPLAY"])
            except Exception:
                return None
        try:
            w = _find(display.screen().root, wm_class)
            if w is None:
                display.close(); return None
            w.change_attributes(event_mask=POINTER_MOTION_MASK | ENTER_WINDOW_MASK | LEAVE_WINDOW_MASK)
            display.sync()
            return cls(display, w)
        except Exception:
            try: display.close()
            except Exception: pass
            return None

    def summary(self):
        """'X server sent the game's window N motion events, the last at (x, y); E enter, L leave', then stops listening. Never raises."""
        try:
            motion = enter = leave = 0; last = None
            self.display.sync()
            while self.display.pending_events():
                e = self.display.next_event()
                if getattr(e, "window", None) is not None and e.window.id != self.window.id: continue
                if e.type == MOTION_NOTIFY: motion += 1; last = (e.event_x, e.event_y)
                elif e.type == ENTER_NOTIFY: enter += 1
                elif e.type == LEAVE_NOTIFY: leave += 1
            return "X server sent the game's window %d motion event%s%s; %d enter, %d leave" % (
                motion, "" if motion == 1 else "s", ", the last at (%d, %d)" % last if last else "", enter, leave)
        except Exception as e:
            return "X server events: unknown (%s)" % e
        finally:
            self.close()

    def close(self):
        try: self.display.close()
        except Exception: pass
