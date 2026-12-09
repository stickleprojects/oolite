"""weston, through its debug scene graph (weston-debug scene-graph), with a VNC seat for keys, the mouse and screenshots (keys = "vnc",
#53). Keyboard focus comes from the protocol log, which the session starts after the compositor (after_start)."""
import os
import re
import shutil
import time

from .common import CaptureBackend, Obs, Plugin, Probe, native_wayland, sh



def vnc_capture(box, env=None, send=None, path="/tmp/uitest-vnc-shot.png"):
    """(w, h, rgb bytes) of box (x, y, w, h) in output coordinates, from the VNC injector's whole-output screenshot (uitest-vncinput
    `shot`), or None. weston-native has no other way to grab the screen (#44, #53)."""
    from .. import fakeinput
    try:
        (send or fakeinput.send)("shot %s" % path)
        from PIL import Image
        with Image.open(path) as im: rgb = im.convert("RGB"); W, H = rgb.size
    except (RuntimeError, OSError):
        return None
    x, y, w, h = box
    x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + w), min(H, y + h)
    if x1 <= x0 or y1 <= y0: return None
    return (x1 - x0, y1 - y0, rgb.crop((x0, y0, x1, y1)).tobytes())



class WestonBackend(CaptureBackend):
    """Native Wayland under weston with a VNC seat (keys = "vnc", #53): the window found and placed through the weston probe (its scene
    graph), grabbed through the VNC injector. Keys and the mouse go through the same injector."""
    def __init__(self, probe, env=None, max_age=1.0, clock=time.monotonic, capture=vnc_capture):
        super().__init__(probe, env, max_age, clock, capture)



WESTON_VIEW = re.compile(r"^\s*View \d+ \(role (\S+), PID (\d+), surface ID (\d+), (.*), 0x[0-9a-f]+\):\s*$")
WESTON_UNMAPPED = re.compile(r"^\s*\[view is not mapped!\]")   # a hidden surface (libdecor-rs 0.1.3 hides its frame this way, #126)
WESTON_POS = re.compile(r"^\s*position: \((-?\d+), (-?\d+)\) -> \((-?\d+), (-?\d+)\)")



def _wrect(m):
    x0, y0, x1, y1 = (int(v) for v in m.groups())
    return (x0, y0, x1 - x0, y1 - y0)



def _encloses(a, b):
    return a[0] <= b[0] and a[1] <= b[1] and a[0] + a[2] >= b[0] + b[2] and a[1] + a[3] >= b[1] + b[3]



WESTON_LAYER = re.compile(r"^Layer \d+ \(pos (0x[0-9a-f]+)\):")
WESTON_FULLSCREEN_LAYER = 0xb0000000   # desktop-shell's fullscreen layer (WESTON_LAYER_POSITION_FULLSCREEN); normal windows are in 0x50000000
WESTON_KEYBOARD = re.compile(r"client 0x[0-9a-f]+ \(PID (\d+)\) ev wl_keyboard@\d+\.(enter|leave)\(\d+, wl_surface@(\d+)")



def parse_weston_scene(text):
    """`weston-debug scene-graph` -> Obs of the newest game window, or None (#45). The game window is an xdg_toplevel view whose
    label names oolite ("top-level window '<title>' of <app id>"); its client area is that view. The wl_subsurface views of the same
    PID listed after it are what libdecor draws: title bar and borders, plus one invisible surface around everything (resize grips),
    which is left out of the frame. Subsurfaces weston marks "[view is not mapped!]", or with no size, are hidden and left out too:
    libdecor-rs 0.1.3 hides a frame by unmapping its subsurfaces, which stay listed (#126). framed = it has visible decoration
    subsurfaces. fullscreen = the view is in desktop-shell's fullscreen layer (#53; None in a dump without layer lines). The dump has no keyboard focus: weston_keyboard_focus() adds it from the protocol log.
    win is the surface ID (the splash and the game window differ); pid is kept for that match."""
    mon = None; wins = []; cur = None; want_pos = None; layer = None
    for line in text.splitlines():
        lm = WESTON_LAYER.match(line)
        if lm: layer = int(lm.group(1), 16); cur = None; want_pos = None; continue
        m = WESTON_VIEW.match(line)
        if m:
            role, pid, sid, label = m.group(1), int(m.group(2)), int(m.group(3)), m.group(4)
            if role == "xdg_toplevel":
                cur = {"pid": pid, "sid": sid, "client": None, "subs": [], "layer": layer} if re.search("oolite", label, re.I) else None
                if cur: wins.append(cur)
                want_pos = "client" if cur else None
            elif role == "wl_subsurface" and cur is not None and pid == cur["pid"]:
                want_pos = "sub"
            else:
                cur = None; want_pos = None
            continue
        if want_pos == "sub" and WESTON_UNMAPPED.match(line): want_pos = None; continue
        pm = WESTON_POS.match(line)
        if pm:
            if mon is None and not line.startswith("\t\t"): mon = _wrect(pm)
            elif want_pos == "client": cur["client"] = _wrect(pm)
            elif want_pos == "sub" and _wrect(pm)[2] > 0 and _wrect(pm)[3] > 0: cur["subs"].append(_wrect(pm))
            want_pos = None
    wins = [w for w in wins if w["client"] and w["client"][2] > 0 and w["client"][3] > 0]
    if not wins: return None
    w = wins[-1]; c = w["client"]
    deco = [r for r in w["subs"] if not _encloses(r, c)]
    xs = [c[0]] + [r[0] for r in deco]; ys = [c[1]] + [r[1] for r in deco]
    xe = [c[0] + c[2]] + [r[0] + r[2] for r in deco]; ye = [c[1] + c[3]] + [r[1] + r[3] for r in deco]
    outer = (min(xs), min(ys), max(xe) - min(xs), max(ye) - min(ys))
    fs = None if w["layer"] is None else int(w["layer"] == WESTON_FULLSCREEN_LAYER)
    return Obs(framed=int(bool(deco)), outer=outer, client=c, win=w["sid"], mon=mon, fullscreen=fs, source="compositor", pid=w["pid"])



def weston_keyboard_focus(log_text):
    """The (PID, surface ID) that has the keyboard, from weston's protocol log filtered to wl_keyboard enter/leave lines
    (`weston-debug proto`, #53), or None when nothing has it. A surface ID in the protocol log is the client's own object ID, the
    same number as the scene graph's "surface ID"."""
    focus = None
    for m in WESTON_KEYBOARD.finditer(log_text or ""):
        pid, what, sid = int(m.group(1)), m.group(2), int(m.group(3))
        if what == "enter": focus = (pid, sid)
        elif focus == (pid, sid): focus = None
    return focus



class WestonProbe(Probe):
    """weston's scene graph through `weston-debug scene-graph` (weston started with --debug, #45): window, title bar, position and
    full-screen state for a native Wayland client, which nothing else can see on weston. Keyboard focus comes from `keyboard_log`, the
    wl_keyboard lines of weston's protocol log, which the session writes where a VNC seat exists (keys = "vnc", #53). Without one,
    headless weston has no keyboard and focus stays None."""
    name = "weston"; cheap = True

    def __init__(self, env=None, run=None, keyboard_log=None):
        self.env = dict(env or os.environ); self.run = run
        self.keyboard_log = keyboard_log if keyboard_log is not None else self.env.get("UITEST_WESTON_KEYBOARD_LOG")

    def observe(self, missing=None):
        if self.run: text = self.run(["weston-debug", "scene-graph"])
        elif shutil.which("weston-debug"): text = sh(["weston-debug", "scene-graph"], self.env, timeout=5)
        else: return Obs()
        o = parse_weston_scene(text)
        if o is None: return Obs()
        if self.keyboard_log:
            try:
                with open(self.keyboard_log, errors="replace") as f: focus = weston_keyboard_focus(f.read())
            except OSError: focus = None
            o.focused = int(focus == (o.pid, o.win))
        return o


def keyboard_log(session):
    """weston's protocol log, kept to its wl_keyboard enter and leave lines: the only record of which window has the keyboard (the
    scene graph has none). The weston probe reads it through UITEST_WESTON_KEYBOARD_LOG (#53)."""
    path = os.path.join(session.log_dir, "weston-keyboard.log")
    session._popen("weston-debug proto | grep --line-buffered -E 'wl_keyboard@[0-9]+\\.(enter|leave)\\('", "weston-keyboard.log")
    os.environ["UITEST_WESTON_KEYBOARD_LOG"] = path


PLUGIN = Plugin(
    name="weston", make_probe=lambda env, backend, **kw: WestonProbe(env), sees_window_state=True,
    # with a VNC seat: the window from its scene graph, screenshots through the VNC injector (#53)
    make_backend=WestonBackend, backend_applies=lambda env, render_ok: native_wayland(env) and env.keys == "vnc",
    # the only grab is the VNC seat, and a second VNC client that leaves makes weston quit (#53)
    outside_shots="weston's only screen grab is the session's own VNC client, and a second VNC client would stop weston when it leaves (#53)",
    after_start=keyboard_log, hook="weston-keyboard-log", hook_applies=lambda env: env.kind == "wayland" and env.keys == "vnc",
    injectors={"vnc": "uitest-vncinput"})
