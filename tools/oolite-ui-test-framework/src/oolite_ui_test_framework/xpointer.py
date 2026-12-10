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
XI_MOTION, XI_ENTER, XI_LEAVE, XI_RAW_MOTION = 6, 7, 8, 17
XI_MOTION_MASK, XI_ENTER_MASK, XI_LEAVE_MASK, XI_RAW_MOTION_MASK = 1 << 6, 1 << 7, 1 << 8, 1 << 17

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
    0 with an XI2 listener on), so that would break the click it watches. So this asks for XI2 on the game's window only when the
    game's own process has loaded SDL3 (game_uses_xi2), and for core events always. That trusts SDL3 to use XI2: it falls back to
    core events where XI2 cannot be set up (an X server without XI 2.0, which XWayland is not), and a client cannot ask the X server
    what another client selected, so the fallback cannot be ruled out from here.

    It also asks for XI2 raw motion on the root window: the device motion the X server got (from GNOME Shell, through XWayland),
    sent whatever window the pointer is over and even while another client grabs the pointer. Raw events are a stream of their own,
    so asking for them takes nothing from any client. Raw motion with no motion to the game's window points at a grab or at delivery;
    no raw motion points at GNOME Shell or XWayland. start() before the moves, summary() after them."""

    def __init__(self, display, window, opcode=None, xi2_window=False, why_not=None):
        # opcode: the XInput extension's major opcode, None without XI2; xi2_window: XI2 events asked for on the game's window;
        # why_not: why they were not (no XI2, or the game has not loaded SDL3)
        self.display, self.window, self.opcode, self.xi2_window, self.why_not = display, window, opcode, xi2_window, why_not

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
            opcode, why_not, xi2_window = _xi2(display), None, False
            if isinstance(opcode, str): opcode, why_not = None, opcode
            else:
                _select(display.screen().root, XI_ALL_MASTER_DEVICES, XI_RAW_MOTION_MASK)   # the master pointer's: one per move
                why_not = game_uses_xi2(display, w)
                if why_not is None:
                    _select(w, XI_ALL_MASTER_DEVICES, XI_MOTION_MASK | XI_ENTER_MASK | XI_LEAVE_MASK); xi2_window = True
            display.sync()
            return cls(display, w, opcode, xi2_window, why_not)
        except Exception:
            try: display.close()
            except Exception: pass
            return None

    def summary(self):
        """'X server got R raw pointer motion events; it sent the game's window N XI2 motion events, the last at (x, y), and M core ones;
        E enter, L leave', then stops listening. Never raises."""
        try:
            raw = xi = core = enter = leave = 0; last = None
            self.display.sync()
            while self.display.pending_events():
                e = self.display.next_event()
                if e.type == GENERIC_EVENT:
                    if self.opcode is None or getattr(e, "extension", None) != self.opcode: continue
                    # raw motion is asked for on the root, the rest on the game's window only, so each of those is the game's
                    # (python-xlib leaves enter, leave and raw events undecoded, so their window could not be checked anyway)
                    if e.evtype == XI_RAW_MOTION: raw += 1
                    elif e.evtype == XI_MOTION: xi += 1; last = (e.data.event_x, e.data.event_y)
                    elif e.evtype == XI_ENTER: enter += 1
                    elif e.evtype == XI_LEAVE: leave += 1
                    continue
                if getattr(e, "window", None) is not None and e.window.id != self.window.id: continue
                if e.type == MOTION_NOTIFY: core += 1; last = last or (e.event_x, e.event_y)
                elif e.type == ENTER_NOTIFY: enter += 1
                elif e.type == LEAVE_NOTIFY: leave += 1
            at = ", the last at (%d, %d)" % last if last else ""
            got = "X server got %d raw pointer motion event%s; it sent " % (raw, _s(raw)) if self.opcode is not None else "X server sent "
            if self.xi2_window:
                sent = "the game's window %d XI2 motion event%s%s, and %d core one%s" % (xi, _s(xi), at, core, _s(core))
            else:
                sent = "the game's window %d core motion event%s%s" % (core, _s(core), at)
            note = " (no XI2%s: %s)" % ("" if self.opcode is None else " on the game's window", self.why_not) if self.why_not else ""
            return "%s%s; %d enter, %d leave%s" % (got, sent, enter, leave, note)
        except Exception as e:
            return "X server events: unknown (%s)" % e
        finally:
            self.close()

    def close(self):
        try: self.display.close()
        except Exception: pass


def _s(n):
    return "" if n == 1 else "s"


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


def _xi2(display):
    """The XInput extension's major opcode, once this client has said it speaks XI 2.2 (a client must say which XI2 it speaks before
    it may select XI2 events; from 2.1 the master pointer's raw motion comes even while another client grabs the pointer, so one
    event per move, where a 2.0 client gets each slave device's too); else why not (a str)."""
    try:
        ext = display.query_extension("XInputExtension")
        if not ext or not ext.present: return "the X server has no XInputExtension"
        _query_version(display, ext.major_opcode, 2, 2)
        return ext.major_opcode
    except Exception as e:
        return str(e) or type(e).__name__


def _query_version(display, opcode, major, minor):
    """XIQueryVersion with the version this client speaks (python-xlib's xinput_query_version always says 2.0)."""
    from Xlib.ext.xinput import XIQueryVersion
    return XIQueryVersion(display=display.display, opcode=opcode, major_version=major, minor_version=minor)


def _select(window, device, mask):
    window.xinput_select_events([(device, mask)])
