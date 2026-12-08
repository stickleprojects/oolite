"""X11 and XWayland: the X backends (python-xlib, or xwininfo/xprop/xdotool when python-xlib is missing), the X11 probe, and the
host helper's backend and probe (host mode)."""
import json
import os
import re
import subprocess

from .. import geometry
from .common import Obs, Plugin, Probe, sh



# ---------------------------------------------------------------- X11 backends
class XToolsBackend:
    """xwininfo / xprop / xdotool / xrandr subprocesses (the original harness' method)."""
    def __init__(self, env=None, cls="oolite"):
        self.env = env; self.cls = cls; self._root = None

    def root_id(self):
        if self._root is None:
            m = re.search(r"Window id: (0x[0-9a-f]+)", sh(["xwininfo", "-root"], self.env)); self._root = int(m[1], 16) if m else 0
        return self._root

    def find_window(self):
        out = sh(["xdotool", "search", "--class", self.cls], self.env).split()
        return int(out[0]) if out else None

    def parent_id(self, w):
        m = re.search(r"Parent window id: (0x[0-9a-f]+)", sh(["xwininfo", "-id", str(w), "-children"], self.env))
        return int(m[1], 16) if m else None

    def abs_geom(self, w):
        t = sh(["xwininfo", "-id", str(w)], self.env)
        try:
            g = {k: int(re.search(p, t)[1]) for k, p in (("w", r"Width: (\d+)"), ("h", r"Height: (\d+)"),
                                                          ("x", r"Absolute upper-left X:\s+(-?\d+)"), ("y", r"Absolute upper-left Y:\s+(-?\d+)"))}
        except TypeError:
            return None
        return (g["x"], g["y"], g["w"], g["h"])

    def active_id(self):
        m = re.search(r"0x[0-9a-f]+", sh(["xprop", "-root", "_NET_ACTIVE_WINDOW"], self.env)); return int(m[0], 16) if m else 0

    def fullscreen(self, w):
        """1 / 0 from the window's _NET_WM_STATE, None if it cannot be read."""
        out = sh(["xprop", "-id", str(w), "_NET_WM_STATE"], self.env)
        if "_NET_WM_STATE" not in out: return None
        return int("_NET_WM_STATE_FULLSCREEN" in out)

    def focus_id(self):
        o = sh(["xdotool", "getwindowfocus"], self.env).strip(); return int(o) if o.isdigit() else None

    def wm_check(self):
        m = re.search(r"0x[0-9a-f]+", sh(["xprop", "-root", "_NET_SUPPORTING_WM_CHECK"], self.env)); return int(m[0], 16) if m else None

    def wm_name(self):
        c = self.wm_check()
        return sh(["xprop", "-id", str(c), "_NET_WM_NAME"], self.env).split("=", 1)[-1].strip().strip('"') if c else ""

    def monitors(self):
        out = []
        for ln in sh(["xrandr", "--listmonitors"], self.env).splitlines()[1:]:
            m = re.search(r"^\s*\d+:\s+\+(\*?)\S+\s+(\d+)/\d+x(\d+)/\d+\+(-?\d+)\+(-?\d+)", ln)
            if m: out.append((int(m[4]), int(m[5]), int(m[2]), int(m[3]), bool(m[1])))
        return out

    def send_key(self, key, window=None):
        sh(["xdotool", "key"] + (["--window", str(window)] if window else []) + [key], self.env)

    def key_down(self, key):
        sh(["xdotool", "keydown", key], self.env)

    def key_up(self, key):
        sh(["xdotool", "keyup", key], self.env)

    def mouse_move(self, window, x, y):
        sh(["xdotool", "mousemove", "--window", str(window), str(x), str(y)], self.env)

    def mouse_down(self):
        sh(["xdotool", "mousedown", "1"], self.env)

    def mouse_up(self):
        sh(["xdotool", "mouseup", "1"], self.env)

    def autorepeat_off(self):
        sh(["xset", "r", "off"], self.env)

    def autorepeat_restore(self):
        sh(["xset", "r", "on"], self.env)

    def autorepeat_on(self):
        """True / False, or None if xset could not tell."""
        m = re.search(r"auto repeat:\s+(on|off)", sh(["xset", "q"], self.env))
        return None if not m else m[1] == "on"



class XlibBackend:
    """python-xlib, one persistent connection. Same interface as XToolsBackend (keys and the mouse still use xdotool)."""
    def __init__(self, env=None, cls="oolite"):
        from Xlib import display
        self.env = env; self.cls = cls.lower()
        self.d = display.Display((env or {}).get("DISPLAY")); self.root = self.d.screen().root

    def _atom(self, n):
        return self.d.intern_atom(n)

    def autorepeat_off(self):
        from Xlib import X
        self.d.change_keyboard_control(auto_repeat_mode=X.AutoRepeatModeOff); self.d.sync()

    def autorepeat_restore(self):
        from Xlib import X
        self.d.change_keyboard_control(auto_repeat_mode=X.AutoRepeatModeOn); self.d.sync()

    def autorepeat_on(self):
        try: return bool(self.d.get_keyboard_control().global_auto_repeat)
        except Exception: return None

    def root_id(self):
        return self.root.id

    def _walk(self, w, depth=0):
        try: kids = w.query_tree().children
        except Exception: return
        for k in kids:
            yield k
            if depth < 4: yield from self._walk(k, depth + 1)

    def find_window(self):
        for w in self._walk(self.root):
            try: c = w.get_wm_class()
            except Exception: c = None
            if c and any(self.cls in x.lower() for x in c): return w.id
        return None

    def _win(self, wid):
        return self.d.create_resource_object("window", wid)

    def parent_id(self, w):
        try: return self._win(w).query_tree().parent.id
        except Exception: return None

    def abs_geom(self, w):
        try:
            win = self._win(w); g = win.get_geometry(); t = self.root.translate_coords(w, 0, 0)
            return (t.x, t.y, g.width, g.height)
        except Exception: return None

    def _prop(self, win, name):
        p = win.get_full_property(self._atom(name), 0)
        return p.value if p is not None else None

    def active_id(self):
        v = self._prop(self.root, "_NET_ACTIVE_WINDOW"); return int(v[0]) if v is not None and len(v) else 0

    def fullscreen(self, w):
        """1 / 0 from the window's _NET_WM_STATE (no property = not full screen), None if the window cannot be read."""
        try: v = self._prop(self._win(w), "_NET_WM_STATE")
        except Exception: return None
        return int(v is not None and self._atom("_NET_WM_STATE_FULLSCREEN") in list(v))

    def focus_id(self):
        try:
            f = self.d.get_input_focus().focus
            return f.id if hasattr(f, "id") else None
        except Exception: return None

    def wm_check(self):
        v = self._prop(self.root, "_NET_SUPPORTING_WM_CHECK"); return int(v[0]) if v is not None and len(v) else None

    def wm_name(self):
        c = self.wm_check()
        if not c: return ""
        v = self._prop(self._win(c), "_NET_WM_NAME")
        return bytes(v).decode("utf-8", "replace") if v is not None else ""

    def monitors(self):
        try:
            return [(m.x, m.y, m.width_in_pixels, m.height_in_pixels, bool(m.primary)) for m in self.root.xrandr_get_monitors().monitors]
        except Exception:
            return XToolsBackend(self.env).monitors()

    def send_key(self, key, window=None):
        XToolsBackend(self.env).send_key(key, window)

    def key_down(self, key):
        XToolsBackend(self.env).key_down(key)

    def key_up(self, key):
        XToolsBackend(self.env).key_up(key)

    def mouse_move(self, window, x, y):
        XToolsBackend(self.env).mouse_move(window, x, y)

    def mouse_down(self):
        XToolsBackend(self.env).mouse_down()

    def mouse_up(self):
        XToolsBackend(self.env).mouse_up()

    def grab(self, w):
        """(width, height, rgb bytes) of window w as drawn on screen (python-xlib get_image), or None."""
        from Xlib import X
        from .. import png
        try:
            win = self._win(w); g = win.get_geometry()
            img = win.get_image(0, 0, g.width, g.height, X.ZPixmap, 0xFFFFFFFF)
            return g.width, g.height, png.bgrx_to_rgb(img.data, g.width, g.height)
        except Exception:
            return None



def x_backend(env=None, prefer="auto"):
    """python-xlib if importable and the display opens, else the subprocess tools."""
    if prefer in ("auto", "xlib"):
        try: return XlibBackend(env)
        except Exception:
            if prefer == "xlib": raise
    return XToolsBackend(env)



class X11Probe(Probe):
    name = "x11"; cheap = True

    def __init__(self, backend):
        self.b = backend

    def observe(self, missing=None):
        w = self.b.find_window()
        if w is None: return None
        client = self.b.abs_geom(w)
        if client is None: return None
        parent = self.b.parent_id(w); root = self.b.root_id()
        fr = geometry.framed(None if parent is None else parent == root)
        outer = self.b.abs_geom(parent) if fr and parent else client
        fs = self.b.fullscreen(w) if hasattr(self.b, "fullscreen") else None
        return Obs(framed=fr, focused=geometry.focused(self.b.active_id(), self.b.focus_id(), w), outer=outer or client, client=client, win=w,
                   fullscreen=fs, source="x11")

    def monitors(self):
        return self.b.monitors()

    def wm_name(self):
        return self.b.wm_name()



class HelperBackend:
    """Host mode: the game runs on the host; X is measured in a helper container sharing the host's X display, by one long-lived
    `python3 -m oolite_ui_test_framework.xtool serve` (see xtool.py). Same interface as the X backends, screenshots and key repeat included."""
    def __init__(self, container, display=None, popen=subprocess.Popen):
        self.ct = container; self.display = display or os.environ.get("DISPLAY", ":0"); self.popen = popen; self.proc = None

    def _start(self):
        self.proc = self.popen(["docker", "exec", "-i", "-e", "DISPLAY=" + self.display, self.ct, "python3", "-u", "-m", "oolite_ui_test_framework.xtool", "serve"],
                               stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)

    def _call(self, *cmd):
        """The command's result; None if the helper failed (it is restarted on the next call)."""
        for _ in range(2):
            if self.proc is None or self.proc.poll() is not None: self._start()
            try:
                self.proc.stdin.write(json.dumps(list(cmd)).encode() + b"\n"); self.proc.stdin.flush()
                d = json.loads(self.proc.stdout.readline() or b"null")
            except (OSError, ValueError):
                self.close(); continue
            if not d or "error" in d: return None
            if "n" in d: return d["r"][0], d["r"][1], self.proc.stdout.read(d["n"])
            return d["r"]
        return None

    def close(self):
        if self.proc is not None:
            try: self.proc.stdin.close(); self.proc.wait(timeout=5)
            except (OSError, subprocess.SubprocessError): self.proc.kill()
        self.proc = None

    def observe(self):
        d = self._call("observe")
        if not d: return None
        t = lambda v: tuple(v) if v else None
        return Obs(framed=d["framed"], focused=d["focused"], outer=t(d["outer"]), client=t(d["client"]), win=d["win"], fullscreen=d.get("fullscreen"),
                   source="x11")

    def find_window(self):
        return self._call("find")

    def abs_geom(self, w):
        g = self._call("geom", w); return tuple(g) if g else None

    def grab(self, w):
        return self._call("grab", w)

    def monitors(self):
        return [tuple(m) for m in self._call("monitors") or []]

    def wm_name(self):
        return self._call("wmname") or ""

    def send_key(self, key, window=None):
        self._call("key", key, window or 0)

    def key_down(self, key):
        self._call("keydown", key)

    def key_up(self, key):
        self._call("keyup", key)

    def mouse_move(self, window, x, y):
        self._call("mousemove", window, x, y)

    def mouse_down(self):
        self._call("mousedown")

    def mouse_up(self):
        self._call("mouseup")

    def autorepeat_on(self):
        return self._call("repeat")

    def autorepeat_off(self):
        self._call("repeat_off")

    def autorepeat_restore(self):
        self._call("repeat_on")



class HelperX11Probe(Probe):
    name = "x11"; cheap = True

    def __init__(self, backend):
        self.b = backend

    def observe(self, missing=None):
        return self.b.observe()

    def monitors(self):
        return self.b.monitors()


PLUGIN = Plugin(
    name="x11",
    make_probe=lambda env, backend, **kw: HelperX11Probe(backend) if isinstance(backend, HelperBackend) else X11Probe(backend or x_backend(env)),
    sees_window_state=True, x_backend=x_backend, finds_window=True)
