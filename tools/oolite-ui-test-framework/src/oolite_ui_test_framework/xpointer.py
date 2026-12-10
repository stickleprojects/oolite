"""Where the X server has the pointer, for the diagnostics of a click whose pointer never reached the game (#128).

On a desktop whose game runs on XWayland, GNOME Shell can say where it moved its pointer (uitest-shellinput logs it), but not
whether XWayland passed it on. This asks the X server itself (python-xlib, the DISPLAY the game uses): the pointer's position and
the window under it (view), and the pointer events it sends the game's window while a click's pointer moves (Watch). No screenshot
is taken."""
import os

# X protocol constants (X.h), so neither the events nor the tests need python-xlib to name them
MOTION_NOTIFY, ENTER_NOTIFY, LEAVE_NOTIFY = 6, 7, 8
ENTER_WINDOW_MASK, LEAVE_WINDOW_MASK, POINTER_MOTION_MASK = 1 << 4, 1 << 5, 1 << 6
# X Input 2 (XI2.h): events come as GenericEvent, with the extension's opcode and an event type of their own
GENERIC_EVENT = 35
XI_ALL_MASTER_DEVICES = 1
XI_MOTION, XI_ENTER, XI_LEAVE = 6, 7, 8
XI_MOTION_MASK, XI_ENTER_MASK, XI_LEAVE_MASK = 1 << 6, 1 << 7, 1 << 8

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
    the X server both had the pointer over the game, and the game did not follow it). X lets any client select pointer events on any
    window, so this hears, from its own connection, the motion the game is sent.

    The X server delivers a pointer event to a window in one kind only, to every client that asked for that kind: X Input 2 (XI2)
    if any client asked for XI2 on the window, else core. SDL3 asks for XI2, so a listener that asks only for core events hears
    nothing even when the click works (CI run 48471671146: 0 core motion events in all 10 runs, 8 of them passed). But a listener
    that asks for XI2 takes the core events away from a game that uses core ones (seen on Xvfb: 3 motion events to the game alone,
    0 with an XI2 listener on), so that would break the click it watches. So this asks for XI2 only when the game's own process has
    loaded SDL3 (game_uses_xi2), and for core events always. start() before the moves, summary() after them."""

    def __init__(self, display, window, xi2=None):
        self.display, self.window, self.xi2 = display, window, xi2   # xi2: the XInput extension's major opcode, or why there is none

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
            why_not = game_uses_xi2(display, w)
            xi2 = _select_xi2(display, w) if why_not is None else why_not
            display.sync()
            return cls(display, w, xi2)
        except Exception:
            try: display.close()
            except Exception: pass
            return None

    def summary(self):
        """'X server sent the game's window N XI2 motion events, the last at (x, y), and M core ones; E enter, L leave', then stops
        listening. Never raises."""
        try:
            xi = core = enter = leave = 0; last = None
            self.display.sync()
            while self.display.pending_events():
                e = self.display.next_event()
                if e.type == GENERIC_EVENT:
                    if not isinstance(self.xi2, int) or getattr(e, "extension", None) != self.xi2: continue
                    # XI2 events are asked for on the game's window only, so each is the game's (python-xlib leaves enter and
                    # leave undecoded, so their window could not be checked anyway)
                    if e.evtype == XI_MOTION: xi += 1; last = (e.data.event_x, e.data.event_y)
                    elif e.evtype == XI_ENTER: enter += 1
                    elif e.evtype == XI_LEAVE: leave += 1
                    continue
                if getattr(e, "window", None) is not None and e.window.id != self.window.id: continue
                if e.type == MOTION_NOTIFY: core += 1; last = last or (e.event_x, e.event_y)
                elif e.type == ENTER_NOTIFY: enter += 1
                elif e.type == LEAVE_NOTIFY: leave += 1
            at = ", the last at (%d, %d)" % last if last else ""
            if isinstance(self.xi2, int):
                return "X server sent the game's window %d XI2 motion event%s%s, and %d core one%s; %d enter, %d leave" % (
                    xi, "" if xi == 1 else "s", at, core, "" if core == 1 else "s", enter, leave)
            return "X server sent the game's window %d core motion event%s%s; %d enter, %d leave (no XI2: %s)" % (
                core, "" if core == 1 else "s", at, enter, leave, self.xi2)
        except Exception as e:
            return "X server events: unknown (%s)" % e
        finally:
            self.close()

    def close(self):
        try: self.display.close()
        except Exception: pass


SDL_WITH_XI2 = "libSDL3"   # the SDL whose X11 backend asks for XI2 pointer events on its windows (SDL2 used core ones)


def game_uses_xi2(display, window, proc="/proc"):
    """None when the game's process (the window's _NET_WM_PID) has loaded SDL3, so it already gets XI2 pointer events and a listener
    asking for them takes nothing from it; else why not (a str). The tests run in the game's container, so its process is visible."""
    try:
        atom = display.intern_atom("_NET_WM_PID")
        prop = window.get_full_property(atom, 6)   # 6: XA_CARDINAL
        if not prop or not len(prop.value): return "the game's window has no _NET_WM_PID"
        pid = int(prop.value[0])
        with open("%s/%d/maps" % (proc, pid)) as f:
            if SDL_WITH_XI2 in f.read(): return None
        return "the game (pid %d) has not loaded %s" % (pid, SDL_WITH_XI2)
    except Exception as e:
        return "cannot tell whether the game uses XI2 (%s)" % (str(e) or type(e).__name__)


def _select_xi2(display, window):
    """Ask for XI2 motion, enter and leave on the window from every master pointer; the XInput major opcode, or why not (a str)."""
    try:
        ext = display.query_extension("XInputExtension")
        if not ext or not ext.present: return "the X server has no XInputExtension"
        display.xinput_query_version()   # a client must say it speaks XI2 before it may select XI2 events
        window.xinput_select_events([(XI_ALL_MASTER_DEVICES, XI_MOTION_MASK | XI_ENTER_MASK | XI_LEAVE_MASK)])
        return ext.major_opcode
    except Exception as e:
        return str(e) or type(e).__name__
