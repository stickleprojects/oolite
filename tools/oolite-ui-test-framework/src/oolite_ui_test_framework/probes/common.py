"""What every probe module shares: Obs (one observation of the game window), the Probe base, the Plugin contract that each module
in this package declares (#111), the capture backend for compositors with no X display, and screenshot cropping."""
import re
import subprocess
import time
from dataclasses import dataclass, field
from typing import Callable, Optional



@dataclass
class Obs:
    framed: Optional[int] = None
    focused: Optional[int] = None
    outer: Optional[tuple] = None        # (x, y, w, h) of the outer window (WM frame if any)
    client: Optional[tuple] = None
    win: Optional[int] = None
    mon: Optional[tuple] = None          # monitor the window should be centred on, if the probe knows it
    centred: Optional[int] = None        # only for answers given by the user
    fullscreen: Optional[int] = None     # 1 if the window manager has the window in full-screen state (_NET_WM_STATE_FULLSCREEN etc.)
    source: str = ""
    asked: dict = field(default_factory=dict)   # {check: 'y'|'n'}
    pid: Optional[int] = None            # the client's process, where the probe knows it (weston: matched against the keyboard focus, #53)

    def merge(self, other, fields=None):
        """Fill our None fields from `other` (restricted to `fields` if given)."""
        for f in ("framed", "focused", "outer", "client", "win", "mon", "centred", "fullscreen"):
            if fields and f not in fields and not (f in ("outer", "client", "win") and "geometry" in fields): continue
            if getattr(self, f) is None and getattr(other, f) is not None: setattr(self, f, getattr(other, f))
        self.asked.update(other.asked)
        if other.source and not self.source: self.source = other.source



def observe_merged(pairs, cheap_only=False):
    """[(probe, fields or None)] -> one Obs merged from them, or None if no probe saw the window. The first probe that knows a field
    gives it; "name:fields" in environments.toml limits a probe to those fields. The tests (session.Session.observe) and
    `python -m oolite_ui_test_framework.probes observe` both merge this way, so a stage script sees what the tests see."""
    res = Obs(); seen = False
    for p, fields in pairs:
        if cheap_only and not p.cheap: continue
        if cheap_only:
            o = p.quick_observe()
        else:   # what is still unknown: only the interactive probe uses it, to ask about just that
            o = p.observe(missing=[f for f in ("framed", "focused", "centred") if getattr(res, f) is None])
        if o is None: continue
        seen = True; res.merge(o, fields)
    return res if seen else None


def sh(cmd, env=None, timeout=15, input=None):
    """stdout of a command ('' on any failure)."""
    try:
        return subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=timeout, input=input).stdout
    except (OSError, subprocess.SubprocessError):
        return ""



def primary_monitor(mons):
    """trial.sh: the monitor flagged primary (the last such), else the first. (x, y, w, h) or None."""
    if not mons: return None
    flagged = [m for m in mons if m[4]]
    return (flagged[-1] if flagged else mons[0])[:4]



# ---------------------------------------------------------------- probes
class Probe:
    name = "probe"
    cheap = False          # cheap enough to call every 0.5 s while sampling

    def observe(self, missing=None):
        return None

    def quick_observe(self):
        """What the startup sampling calls on a cheap probe; a probe whose full observe() is slow overrides it."""
        return self.observe()

    def monitors(self):
        return []

    def close(self):
        pass



class NullProbe(Probe):
    name = "none"

    def observe(self, missing=None):
        return Obs()



def parse_shot_meta(out):
    """gdbus' reply to a ScreenShot2 capture -> {width, height, stride, format, scale}, or None. format is a QImage::Format number."""
    meta = {}
    for k in ("width", "height", "stride", "format"):
        m = re.search(r"'%s': <uint32 (\d+)>" % k, out)
        if not m: return None
        meta[k] = int(m[1])
    m = re.search(r"'scale': <([0-9.]+)>", out); meta["scale"] = float(m[1]) if m else 1.0
    return meta



def crop_rgba(data, meta, box):
    """Rows of a raw ScreenShot2 image -> rgb bytes of box (x, y, w, h, in image pixels), clipped to the image. -> (w, h, rgb) or None.
    QImage formats 16-18 (RGBX/RGBA8888) are R G B A in memory; 4-6 (RGB32/ARGB32) are B G R A on little-endian machines."""
    W, H, stride, fmt = meta["width"], meta["height"], meta["stride"], meta["format"]
    if fmt not in (4, 5, 6, 16, 17, 18) or len(data) < stride * H: return None
    x0, y0 = max(0, box[0]), max(0, box[1]); x1, y1 = min(W, box[0] + box[2]), min(H, box[1] + box[3])
    if x1 <= x0 or y1 <= y0: return None
    w, h = x1 - x0, y1 - y0
    rows = b"".join(data[y * stride + 4 * x0: y * stride + 4 * x1] for y in range(y0, y1))
    if fmt in (4, 5, 6):
        from .. import png
        return w, h, png.bgrx_to_rgb(rows, w, h)
    out = bytearray(w * h * 3); out[0::3] = rows[0::4]; out[1::3] = rows[1::4]; out[2::3] = rows[2::4]
    return w, h, bytes(out)


class CaptureBackend:
    """A compositor with no X display (#111): the game window found and placed through the compositor's probe, and grabbed with a
    capture function, capture(box, env) -> (width, height, rgb bytes) of box (x, y, w, h) in output coordinates, or None. Observations
    are reused for max_age seconds, since each costs the probe a round trip."""
    def __init__(self, probe, env=None, max_age=1.0, clock=time.monotonic, capture=None):
        self.probe = probe; self.env = env; self.max_age = max_age; self.clock = clock; self.capture = capture
        self._obs = None; self._t = None

    def _observe(self):
        """The last observation, re-taken when older than max_age."""
        if self._t is None or self.clock() - self._t > self.max_age:
            self._obs = self.probe.observe(); self._t = self.clock()
        return self._obs

    def find_window(self):
        o = self._observe()
        return 1 if o is not None and o.client is not None else None

    def abs_geom(self, w):
        o = self._observe()
        return o.client if o is not None else None

    def grab(self, w):
        g = self.abs_geom(w)
        return self.grab_area(g) if g else None

    def grab_area(self, box):
        """(width, height, rgb bytes) of box (x, y, w, h) in output coordinates, or None: a window's area, or the whole screen."""
        return self.capture(box, self.env)


def native_wayland(env):
    """The environment runs the game on native Wayland in a compositor the framework started (not the host, not a stage)."""
    return env.kind == "wayland" and env.session == "Wayland native"


def asked(render_ok):
    """render_ok is a bool, or a callable asked only when the answer matters (the render-device check)."""
    return render_ok() if callable(render_ok) else bool(render_ok)


@dataclass(frozen=True)
class Plugin:
    """What a probe module declares as its module-level PLUGIN (#111). The framework finds the modules in this package by itself
    (probes/__init__.py), so adding a compositor means adding one module: no shared code names one."""
    name: str                                    # as used in environments.toml, e.g. probes = ["sway"]; the module's own name
    make_probe: Callable                         # (env vars, backend, **probe_kw) -> Probe
    sees_window_state: bool = False              # reports the window's size and full-screen state, which the F12 tests are judged by
    x_backend: Optional[Callable] = None         # needs an X display: (env vars) -> the X backend, made when none exists yet; without
                                                 # DISPLAY the probe is skipped
    finds_window: bool = False                   # window_present() asks the backend rather than whether the game is alive
    make_backend: Optional[Callable] = None      # (probe, env vars) -> the backend, for an environment where backend_applies
    backend_applies: Callable = lambda env, render_ok: True   # (env, render_ok) -> bool
    after_start: Optional[Callable] = None       # (session) -> None, once the compositor is up, where hook_applies
    hook: str = ""                               # after_start's name in session.plan()
    hook_applies: Callable = lambda env: False   # (env) -> bool
    injectors: dict = field(default_factory=dict)   # keys mode in environments.toml -> the key injector binary it runs
    outside_shots: str = ""                      # why screenshots cannot be taken from another process than the session's ("" = they
                                                 # can), for `probes observe --screenshot / --window-shot`
