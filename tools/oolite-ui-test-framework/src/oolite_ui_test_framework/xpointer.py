"""Where the X server has the pointer, for the diagnostics of a click whose pointer never reached the game (#128).

On a desktop whose game runs on XWayland, GNOME Shell can say where it moved its pointer (uitest-shellinput logs it), but not
whether XWayland passed it on. This asks the X server itself (python-xlib, the DISPLAY the game uses): the pointer's position and
the window under it. No screenshot is taken."""
import os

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
