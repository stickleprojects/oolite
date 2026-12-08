"""sway, through its IPC (swaymsg get_tree). On native Wayland the window is grabbed with grim (wlroots screencopy), and keys and the
mouse go through the virtual-keyboard and virtual-pointer protocols (keys = "virtual")."""
import glob
import json
import os
import re
import shutil
import subprocess
import time

from .common import CaptureBackend, Obs, Plugin, Probe, native_wayland, sh



def grim_capture(box, env=None, run=subprocess.run):
    """(w, h, rgb bytes) of box (x, y, w, h) in output coordinates, grabbed with grim (wlroots screencopy) as a binary PPM, or None."""
    x, y, w, h = box
    try: p = run(["grim", "-t", "ppm", "-g", "%d,%d %dx%d" % (x, y, w, h), "-"], capture_output=True, env=env, timeout=15)
    except (OSError, subprocess.TimeoutExpired): return None
    m = re.match(rb"P6\s+(\d+)\s+(\d+)\s+255\s", p.stdout) if p.returncode == 0 else None
    if not m: return None
    pw, ph = int(m[1]), int(m[2]); data = p.stdout[m.end():m.end() + pw * ph * 3]
    return (pw, ph, data) if len(data) == pw * ph * 3 else None



class SwayBackend(CaptureBackend):
    """Native Wayland under sway: the window found and placed through the sway probe (its tree), grabbed with grim. Keys and the mouse go
    through the virtual-keyboard and virtual-pointer protocols (keys = "virtual")."""
    def __init__(self, probe, env=None, max_age=1.0, clock=time.monotonic, capture=grim_capture):
        super().__init__(probe, env, max_age, clock, capture)



def parse_sway_tree(tree, outputs=None):
    """sway get_tree JSON (dict) -> Obs for the oolite window, or None."""
    def walk(n):
        yield n
        for k in n.get("nodes", []) + n.get("floating_nodes", []): yield from walk(k)
    for n in walk(tree):
        if n.get("pid") and re.search("oolite", (n.get("app_id") or "") + (n.get("window_properties") or {}).get("class", ""), re.I):
            r = n["rect"]
            fr = int((n.get("deco_rect") or {}).get("height", 0) > 0 or n.get("current_border_width", 0) > 0)
            o = Obs(framed=fr, focused=int(bool(n.get("focused"))), outer=(r["x"], r["y"], r["width"], r["height"]),
                    fullscreen=int((n.get("fullscreen_mode") or 0) > 0), source="compositor")
            w = n.get("window_rect")   # the client area, relative to rect
            if w: o.client = (r["x"] + w["x"], r["y"] + w["y"], w["width"], w["height"])
            for out in outputs or []:
                if out.get("focused") or o.mon is None: q = out["rect"]; o.mon = (q["x"], q["y"], q["width"], q["height"])
            return o
    return None



class SwayProbe(Probe):
    name = "sway"; cheap = True

    def __init__(self, env=None):
        self.env = env or os.environ

    def _msg(self, t):
        socks = glob.glob(os.path.join(self.env.get("XDG_RUNTIME_DIR", "/run/user/%d" % os.getuid()), "sway-ipc.*.sock"))
        if not socks or not shutil.which("swaymsg"): return None
        try: return json.loads(sh(["swaymsg", "-s", socks[0], "-t", t], dict(self.env)))
        except ValueError: return None

    def observe(self, missing=None):
        tree = self._msg("get_tree")
        return (parse_sway_tree(tree, self._msg("get_outputs")) if tree else None) or Obs()


PLUGIN = Plugin(
    name="sway", make_probe=lambda env, backend, **kw: SwayProbe(env), sees_window_state=True,
    # the window from its tree, screenshots with grim (wlroots screencopy)
    make_backend=SwayBackend, backend_applies=lambda env, render_ok: native_wayland(env),
    injectors={"virtual": "uitest-wlrinput"})
