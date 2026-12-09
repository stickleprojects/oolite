"""python -m oolite_ui_test_framework.probes observe SPEC [SPEC ...] [--wait S] [--settle S] [--screenshot PNG] [--window-shot PNG]

Print the game window as the probes see it, as observe.sh's JSON line (stages/README.md, "observe.sh output"), so a stage's observe.sh
can use any probe (#80 step 2c).

  SPEC               a probe as environments.toml names it: x11, kwin, sway, weston ..., or name:fields to take only those fields
                     from it (kwin:framed,focused). Several are merged as the tests merge them: the first that knows a field gives it.
  --wait SECONDS     wait up to SECONDS for a game window (default 60; 0 = look once); exit 1 if none appears
  --settle SECONDS   once there, wait SECONDS more before measuring (default 5), so it has its final size and place
  --screenshot PNG   also save the whole screen
  --window-shot PNG  also save the game window's content; exit 1 if there is no game window or the screenshot fails

A field no probe measured is null. With an x11 probe the game is taken to be an X11 client. The screen size is the probe's monitor,
else the X root window's, else $UITEST_SCREEN (WxH)."""
import argparse
import json
import os
import re
import sys
import time

from . import plugins
from .common import observe_merged


class ObserveFailed(SystemExit):
    """Exit 1 with a message saying what is wrong."""
    def __init__(self, msg):
        super().__init__("probes observe: " + msg)


USAGE = "python -m oolite_ui_test_framework.probes observe SPEC [SPEC ...] [--wait S] [--settle S] [--screenshot PNG] [--window-shot PNG]"


def parser():
    p = argparse.ArgumentParser(prog="python -m oolite_ui_test_framework.probes observe",
                                description="The game window as the probes see it, as observe.sh's JSON line.")
    p.add_argument("specs", nargs="+", metavar="SPEC", help="probe[:field,field], as in environments.toml's probes")
    p.add_argument("--wait", type=int, default=60, metavar="SECONDS")
    p.add_argument("--settle", type=int, default=5, metavar="SECONDS")
    p.add_argument("--screenshot", metavar="PNG"); p.add_argument("--window-shot", metavar="PNG")
    return p


def make_probes(specs, env, found=None):
    """SPECs -> ([(name, probe, fields or None)], X backend or None). Probes that need an X display share one backend."""
    found = plugins() if found is None else found
    backend = None; out = []
    try:
        for spec in specs:
            name, _, f = spec.partition(":")
            p = found.get(name)
            if p is None: raise ObserveFailed("no probe %r (have: %s)" % (name, ", ".join(found)))
            if p.x_backend is not None and backend is None:
                if not env.get("DISPLAY"): raise ObserveFailed("probe %s needs an X display, and DISPLAY is not set" % name)
                backend = p.x_backend(env)
            out.append((name, p.make_probe(env, backend), tuple(f.split(",")) if f else None))
    except BaseException:
        close(out, backend); raise   # the ones made so far: a kwin probe already runs dbus-monitor (#134)
    return out, backend


def close(probes, backend=None):
    """Stop what the probes started (kwin: dbus-monitor and its watcher script in KWin), so no call leaves anything running (#134)."""
    for _, p, _ in probes: p.close()
    if hasattr(backend, "close"): backend.close()


def look(probes):
    """One merged observation, or None while there is no game window with a size (a desktop may list a new window as 0x0)."""
    o = observe_merged([(p, f) for _, p, f in probes])
    return o if o is not None and o.outer is not None and o.outer[2] > 0 and o.outer[3] > 0 else None


def wait_for_window(probes, wait, settle, sleep=time.sleep, clock=time.monotonic):
    """The game window once it appeared (within wait s) and settled (settle s more), or None."""
    end = clock() + wait
    o = look(probes)
    while o is None and clock() < end:
        sleep(0.5); o = look(probes)
    if o is not None and settle:
        sleep(settle); o = look(probes)
    return o


def flag(v):
    return None if v is None else bool(v)


def to_observe_json(o, screen, client="wayland"):
    """Obs (or None: no game window) -> observe.sh's JSON line. screen: (w, h); client: "x11" or "wayland". Unknown fields are null."""
    if o is None or o.outer is None:
        return json.dumps({"screen": list(screen), "game": False, "windows": []})
    outer = list(o.outer); content = list(o.client) if o.client is not None else None
    win = {"client": client, "decorated": flag(o.framed), "focus": flag(o.focused), "fullscreen": flag(o.fullscreen), "maximized": None,
           "title_bar": max(0, content[1] - outer[1]) if content else None, "frame": outer, "buffer": content, "content": content}
    return json.dumps({"screen": list(screen), "game": True, "windows": [win]})


def screen_size(o, env, backend=None):
    """The probe's monitor, else the X root window (the x11 probe gives no monitor), else $UITEST_SCREEN."""
    if o is not None and o.mon is not None: return o.mon[2], o.mon[3]
    root = backend.abs_geom(backend.root_id()) if backend is not None else None
    if root and root[2] > 0 and root[3] > 0: return root[2], root[3]
    m = re.fullmatch(r"(\d+)x(\d+)", env.get("UITEST_SCREEN", ""))
    if not m: raise ObserveFailed("the probe gave no monitor, and UITEST_SCREEN is not WxH (e.g. 1920x1080)")
    return int(m[1]), int(m[2])


def shot_backend(probes, backend, env, found=None):
    """What takes screenshots here: the X backend where there is an X display, else the first probe's own backend."""
    found = plugins() if found is None else found
    if backend is not None:
        if getattr(backend, "grab", None) is None: raise ObserveFailed("no screenshots here: this X session cannot grab windows (python-xlib is missing)")
        return backend
    for name, probe, _ in probes:
        p = found[name]
        if p.outside_shots: raise ObserveFailed("no screenshots here: " + p.outside_shots)
        if p.make_backend is not None: return p.make_backend(probe, env)
    raise ObserveFailed("no screenshots here: none of the probes %s can take one" % ", ".join(n for n, _, _ in probes))


def save(shot, path, what):
    if not shot: raise ObserveFailed("the %s screenshot failed" % what)
    from .. import png
    png.write_png(path, *shot)


def main(argv=None, env=None):
    argv = sys.argv[1:] if argv is None else argv; env = dict(os.environ if env is None else env)
    if not argv or argv[0] != "observe":
        raise SystemExit("usage: %s   (probes: %s)" % (USAGE, ", ".join(plugins())))
    a = parser().parse_args(argv[1:])
    if a.wait < 0 or a.settle < 0: raise ObserveFailed("--wait and --settle are whole numbers of seconds, 0 or more")
    for path in (a.screenshot, a.window_shot):
        folder = os.path.dirname(os.path.abspath(path)) if path else ""
        if path and not (os.path.isdir(folder) and os.access(folder, os.W_OK)):
            raise ObserveFailed("cannot save the screenshot: folder %s does not exist or is not writable" % folder)
    probes, backend = make_probes(a.specs, env)
    try: observe(a, env, probes, backend)
    finally: close(probes, backend)


def observe(a, env, probes, backend):
    o = wait_for_window(probes, a.wait, a.settle)
    screen = screen_size(o, env, backend)
    print(to_observe_json(o, screen, "x11" if any(n == "x11" for n, _, _ in probes) else "wayland"), flush=True)
    if a.screenshot or a.window_shot:
        b = shot_backend(probes, backend, env)
        x = hasattr(b, "root_id")   # an X backend grabs X windows; the others grab an area of the screen
        if a.screenshot:
            save(b.grab(b.root_id()) if x else b.grab_area((0, 0) + tuple(screen)), a.screenshot, "whole-screen")
        if a.window_shot:
            if o is None: raise ObserveFailed("no game window to take a --window-shot of: is the game running?")
            save(b.grab(b.find_window()) if x else b.grab_area(o.client or o.outer), a.window_shot, "window")
    if o is None:
        raise ObserveFailed("no game window after %d s. Is the game running?" % a.wait)


if __name__ == "__main__":
    main()
