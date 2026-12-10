"""Scenarios, written once and run in every environment. They only RECORD raw observations (a dict per run, RESULT fields);
geometry.apply() turns geometry into dx/dy/centred later. Startup samples every 0.5 s: splash = first sighting, post = first sample 2 s
after the window size first changes, end = the state once it has not changed for `settle` s after post (at most 14 s, as trial.sh).
splash_frame = whether any sample before that size change showed a title bar on the borderless splash (#94); NA when no size change
was seen, because then the first sighting may have been the game window. startup_sizes = each window size seen, in order, with when
(ms after the start of sampling), e.g. 768x768@500,1280x720@3000: what the sampler saw when it could not tell the splash apart (#143).
With x_events (the GNOME stages cells), the sampler also wakes the moment the X server maps a game window, instead of only every
`sample` s: the splash lasts only as long as the game loads, under a second from the second launch on, and fixed samples missed it in
half the runs (#143). startup_x_windows = each game window the X server mapped, with its creation size and when (xwindows.py)."""
import os
import re
import shutil
import subprocess
import tempfile
import time
import dataclasses
from dataclasses import dataclass

from . import game_log, geometry, xwindows
from .probes.common import Obs


@dataclass
class Opts:
    wait: float = 14.0
    sample: float = 0.5
    post_delay: float = 2.0
    settle: float = 3.0   # stop sampling once post is taken and the window has not changed for this long; 0 = always sample for `wait`
    tol: int = geometry.DEFAULT_TOL
    toggle: bool = False
    x_events: bool = False   # wake on the X server's window events too (xwindows.MapWatch), not only every `sample` s (#143)


class Clock:
    monotonic = staticmethod(time.monotonic)
    sleep = staticmethod(time.sleep)


# Turns on the game's own key-press log lines ("Keydown scancode = ..."), so <name>.logs/ shows whether a key reached the game.
# A loose logcontrol.plist in an AddOns folder overrides the built-in log settings (src/Core/OOLogging.m).
KEY_LOGGING_PLIST = "{\n\tinput.keyMapping.keyPress = yes;\n}\n"


def add_key_logging(run_dir):
    """Write GameData/AddOns/logcontrol.plist into the run folder (the AppImage uses the GameData folder next to it), unless one exists."""
    path = os.path.join(run_dir, "GameData", "AddOns", "logcontrol.plist")
    if os.path.exists(path): return
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f: f.write(KEY_LOGGING_PLIST)


WINDOW = (1280, 720)          # the windowed size a test asks for where it fits the screen
SMALL_WINDOW = (800, 600)     # otherwise
FRAME_ROOM = (16, 64)         # left on the screen for the window manager's borders and title bar
OVERSIZE = 256                # how much larger than the screen the 'saved window larger than the screen' case asks for (#10)


def window_size_for(screen, oversize=False):
    """The windowed size a test sets as the game's saved size, so results do not depend on whatever a previous real run saved in
    GameData/oolite.plist: WINDOW where it fits `screen` (x, y, w, h) with room for a frame, else SMALL_WINDOW. oversize: larger than
    the screen on purpose, as for a player who saved a window on a bigger screen."""
    if not screen: return WINDOW
    sw, sh = screen[2:4]
    if oversize: return (sw + OVERSIZE, sh + OVERSIZE)
    fits = WINDOW[0] + FRAME_ROOM[0] <= sw and WINDOW[1] + FRAME_ROOM[1] <= sh
    return WINDOW if fits else SMALL_WINDOW


def set_window_size(run_dir, size):
    """Write size as the saved window size in the run folder's GameData/oolite.plist (an old-style plist), keeping the other keys."""
    path = os.path.join(run_dir, "GameData", "oolite.plist")
    text = open(path).read() if os.path.exists(path) else "{\n}\n"
    for key, v in (("window_width", size[0]), ("window_height", size[1])):
        entry = '"%s" = %d;' % (key, v)
        text, n = re.subn(r'"?%s"?\s*=\s*\d+;' % key, entry, text)
        if not n: text = text[:text.rindex("}")] + "    %s\n}" % entry + text[text.rindex("}") + 1:]
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f: f.write(text)


class Game:
    """The AppImage in a fresh copy of its folder (other AppImages left out), so GameData is per run.
    keep_log: path to copy the game's Latest.log to on stop (the run folder is deleted)."""
    def __init__(self, app, args=(), env=None, keep_log=None, window=None):
        self.app = os.path.realpath(app); self.args = list(args); self.env = env or {}; self.dir = None; self.proc = None; self.keep_log = keep_log
        self.window = window   # (w, h) written as the saved window size before the game starts, or None to keep GameData's

    def start(self):
        self.dir = tempfile.mkdtemp(prefix="uitest-run.", dir="/tmp")
        src = os.path.dirname(self.app)
        for n in os.listdir(src):
            if n.endswith(".AppImage"): continue
            p = os.path.join(src, n)
            shutil.copytree(p, os.path.join(self.dir, n)) if os.path.isdir(p) else shutil.copy2(p, self.dir)
        shutil.copy2(self.app, self.dir)
        add_key_logging(self.dir)
        if self.window: set_window_size(self.dir, self.window)
        env = dict(os.environ); env.update(self.env); env["APPIMAGE_EXTRACT_AND_RUN"] = "1"
        self.log = open(os.path.join(self.dir, "out.log"), "w")
        self.proc = subprocess.Popen(["./" + os.path.basename(self.app)] + self.args, cwd=self.dir, env=env, stdout=self.log, stderr=subprocess.STDOUT,
                                     start_new_session=True)
        return self

    def alive(self):
        return subprocess.run(["pgrep", "-f", "appimage_extracted"], capture_output=True).returncode == 0

    def stop(self, sleep=time.sleep, cap=2.0, poll=0.1):
        """Ask the game to quit, wait until it has gone (at most `cap` seconds), then kill whatever is left. Gone means the game AND our
        child, the AppImage runtime, which deletes its extracted copy after the game exits: a game started during that clean-up got its
        keys late (title-menu tests failed)."""
        for pat in ("appimage_extracted", r"/tmp/uitest-run\."): subprocess.run(["pkill", "-f", pat], capture_output=True)
        for _ in range(int(cap / poll)):
            if (self.proc is None or self.proc.poll() is not None) and not self.alive(): break
            sleep(poll)
        subprocess.run(["pkill", "-9", "-f", "appimage_extracted"], capture_output=True)
        if self.dir and self.keep_log: self.save_log(self.keep_log)
        if self.dir: shutil.rmtree(self.dir, ignore_errors=True)

    def save_log(self, dest):
        for root, _, files in os.walk(self.dir):
            if "Latest.log" in files:
                try:
                    os.makedirs(os.path.dirname(dest) or ".", exist_ok=True); shutil.copy2(os.path.join(root, "Latest.log"), dest)
                except OSError: pass
                return


def _size(o):
    return None if o is None or o.outer is None else (o.outer[2], o.outer[3])


def _toggle_size(o):
    """Size of the game's own (client) area where the probe reports it, else of the outer window. F12 must be judged on the client: a
    maximised window's frame already covers the screen, so going fullscreen only drops the title bar and the outer size stays the same
    (PR #774 with a saved window larger than the screen, #10)."""
    g = None if o is None else (o.client or o.outer)
    return None if g is None else (g[2], g[3])


def _toggle_obs(session):
    """The cheap probes for the size; the full-screen state from the full observation where they lack it (native KWin has no X11 probe:
    only the KWin script, which is not cheap, sees it)."""
    o = session.observe(cheap_only=True)
    if o is not None and o.fullscreen is not None: return o
    f = session.observe()
    if o is None: return f
    return dataclasses.replace(o, fullscreen=None if f is None else f.fullscreen)


def _wait_fullscreen(session, o0, clock, limit=3.0, step=0.5):
    """Wait for the result, not a fixed time: look every `step` s until F12 has taken the window to full screen, at most `limit` s.
    Returns the last observation. The game's log is checked only after this, and only to decide whether resending is safe: it is written
    about every 2 s (game_log.py), which `limit` covers."""
    t0 = clock.monotonic()
    while True:
        clock.sleep(step); o1 = _toggle_obs(session)
        if _went_fullscreen(o0, o1) or clock.monotonic() - t0 >= limit: return o1


def _fs(o):
    return None if o is None else o.fullscreen


def _went_fullscreen(o0, o1):
    """Did F12 take the window to full screen? By the window manager's full-screen state where both observations have it. Otherwise by
    size, which cannot tell where the windowed client area already is the screen size: KWin 5.27 X11 fits a window larger than the
    screen that way (#42)."""
    if _fs(o0) is not None and _fs(o1) is not None: return _fs(o0) == 0 and _fs(o1) == 1
    s0, s1 = _toggle_size(o0), _toggle_size(o1)
    return s0 is not None and s1 is not None and s0 != s1


def f12_presses(game):
    """F12 presses the game has logged (game_log.py); the waits in run_toggle are longer than the game's 2 s log flush."""
    return game_log.keydowns(game, "F12")


def decorated(o):
    """1 if the window has a title bar, 0 if not, None if this observation cannot tell (#94). Where the probe knows both rectangles:
    a title bar = the client area starts further below the top of the outer window than it ends above its bottom. Equal margins all
    round are not a title bar: weston's X window manager puts a borderless window in a frame 32 px larger on every side and paints only
    a drop shadow there (xwayland/window-manager.c, the "shadow" case; theme margin 32 in shared/cairo-util.c). The probes' own
    `framed` flags are not used then: the X11 probe's only says the window was reparented (openbox and xfwm4 reparent a borderless
    window too), and KWin's noBorder and sway's border width said "framed" for a splash whose frame was exactly its 768x768 content
    (rel264 run, 2026-12-07). A compositor probe without a client rectangle falls back to its flag."""
    if o is None: return None
    if o.outer is not None and o.client is not None:
        top = o.client[1] - o.outer[1]; bottom = (o.outer[1] + o.outer[3]) - (o.client[1] + o.client[3])
        return int(top > bottom)
    return None if o.source == "x11" else o.framed


def _sample_startup(session, opts, clock, watch, t0, sizes):
    """The sampling loop of run_startup: (splash outer, ms of the first size change, splash title bar, post outer). Appends each new
    window size to `sizes`. With a watch it waits on the X server's window events between samples (a new game window wakes it)."""
    fsize = None; chg = None; spl = None; spl_dec = None; post = None; last = None; since = 0
    while True:
        el = (clock.monotonic() - t0) * 1000
        if el >= opts.wait * 1000: break
        o = session.observe(cheap_only=True)
        now = None if o is None else (o.outer, o.focused, o.framed)
        if now != last: last = now; since = el
        if opts.settle and post is not None and el - since >= opts.settle * 1000: break
        if o is not None and o.outer is not None:
            if not sizes or sizes[-1][0] != _size(o): sizes.append((_size(o), int(el)))
            if spl is None: spl = o.outer; fsize = _size(o)
            if chg is None and _size(o) != fsize: chg = el
            if chg is None and decorated(o) is not None: spl_dec = max(spl_dec or 0, decorated(o))
            if chg is not None and post is None and el >= chg + opts.post_delay * 1000: post = o.outer
        watch.wait(opts.sample) if watch else clock.sleep(opts.sample)
    return spl, chg, spl_dec, post


def run_startup(session, game, opts=Opts(), clock=Clock):
    """Sample until the window has settled (at most opts.wait seconds), then take the final observation. Returns the raw record
    (geometry strings; no dx/dy yet)."""
    t0 = clock.monotonic()
    sizes = []   # each window size seen, in order, with when (ms): why the splash could not be told apart (#143)
    watch = xwindows.MapWatch.start() if opts.x_events else None
    try:
        spl, chg, spl_dec, post = _sample_startup(session, opts, clock, watch, t0, sizes)
    finally:
        x_windows = watch.windows() if watch else None
        if watch: watch.close()
    rec = {"tol": opts.tol, "startup_sizes": ",".join("%dx%d@%d" % (w, h, ms) for (w, h), ms in sizes[:8]) or None,
           "startup_x_windows": x_windows or None}
    if not session.window_present(game):
        rec.update(frame=0, focus=0, centred=0, exited=1, dx=None, dy=None, splash_frame=spl_dec if chg is not None else None)
        return rec
    o = session.observe() or Obs()
    mon = o.mon or session.primary
    rec.update(frame=o.framed, focus=o.focused, exited=0, outer=geometry.fmt_geom(o.outer), mon=geometry.fmt_geom(mon),
               splash_outer=geometry.fmt_geom(spl), post_outer=geometry.fmt_geom(post), centred=o.centred, source=o.source or None,
               splash_frame=spl_dec if chg is not None else None)
    rec["client"] = geometry.fmt_geom(o.client) if o.client else None
    if o.asked: rec["asked"] = ",".join("%s:%s" % (k, v) for k, v in o.asked.items())
    rec.update(probe_libraries())   # the game window is up: its decorations are loaded by now (#98)
    return rec


def _hold(session, key, clock, seconds=1.0):
    """Press `key` and hold it for about one frame of the slow software-GL game (a tap shorter than a frame is never seen by it)."""
    session.key_down(key); clock.sleep(seconds); session.key_up(key)


def run_toggle(session, game, opts=Opts(), clock=Clock, shoot=lambda stage: None):
    """F12 = toggleScreenMode: windowed -> fullscreen -> windowed, then measure again. Returns t_* fields (geometry in t_outer).
    shoot(stage) is called at "before", "fullscreen" and "after" (screenshots)."""
    ok = 0; method = "key"; t = {}
    win = session.window_id()
    if win is not None:
        o0 = _toggle_obs(session); shoot("before"); n0 = f12_presses(game)
        _hold(session, "F12", clock); o1 = _wait_fullscreen(session, o0, clock)
        # resend only if the game never saw the first F12: a second press after one that worked switches it straight back (#42)
        if not _went_fullscreen(o0, o1) and f12_presses(game) in (None, n0):
            session.send_key("F12", win); method = "sendevent"; o1 = _wait_fullscreen(session, o0, clock)
        if _went_fullscreen(o0, o1):
            ok = 1; shoot("fullscreen")
            if method == "sendevent": session.send_key("F12", win)
            else: _hold(session, "F12", clock)
            clock.sleep(4)
        t.update(t_fs_before=_fs(o0), t_fs_during=_fs(o1), t_judged_by="state" if _fs(o0) is not None and _fs(o1) is not None else "size")
    t["t_ok"] = ok; t["t_method"] = method
    if ok: shoot("after")
    # a full observation, as after startup: on XWayland only the compositor probe sees the frame (the X11 probe needs reparenting)
    o = session.observe() if ok else None
    if ok and o is not None:
        t.update(t_frame=o.framed, t_focus=o.focused, t_outer=geometry.fmt_geom(o.outer), t_fs_after=o.fullscreen)
    else:
        t.update(t_frame=0, t_focus=0, t_dx=None, t_dy=None, t_centred=0)
    return t


GAME_MARK = "appimage_extracted"   # the game runs from /tmp/appimage_extracted_<hash>/ (APPIMAGE_EXTRACT_AND_RUN=1, Game.start)


def libraries_loaded(pids=None, read=None):
    """What the running game loaded for window decorations, from /proc/<pid>/maps (#98): {decor_plugin, host_gtk}.
    decor_plugin: the libdecor plugin(s) mapped, e.g. 'gtk:host' or 'cairo:bundled' ('none' if none; libdecor-rs has no plugins).
    host_gtk: 1 if a GTK library from outside the AppImage is mapped, else 0. Both None when no game process could be read."""
    if pids is None:
        pids = subprocess.run(["pgrep", "-f", GAME_MARK], capture_output=True, text=True).stdout.split()
    read = read or (lambda pid: open("/proc/%s/maps" % pid).read())
    plugins, gtk, seen = set(), 0, False
    for pid in pids:
        try: maps = read(pid)
        except OSError: continue
        seen = True
        for line in maps.splitlines():
            path = line.split(None, 5)[5] if len(line.split(None, 5)) == 6 else ""
            where = "bundled" if GAME_MARK in path else "host"
            m = re.search(r"/libdecor/plugins-\d+/libdecor-(\w+)\.so", path)
            if m: plugins.add("%s:%s" % (m[1], where))
            if re.search(r"/libgtk-[34]\.so", path) and where == "host": gtk = 1
    if not seen: return {"decor_plugin": None, "host_gtk": None}
    return {"decor_plugin": ",".join(sorted(plugins)) or "none", "host_gtk": gtk}


def probe_libraries():
    """libraries_loaded(), never raising: a probe that cannot read the game says so (None) instead of failing the run."""
    try: return libraries_loaded()
    except Exception: return {"decor_plugin": None, "host_gtk": None}


def record(session, game, wm, build, screen, run, opts=Opts(), clock=Clock):
    """One full run -> final RESULT record (with checks applied at opts.tol). The caller starts and stops the game."""
    rec = run_startup(session, game, opts, clock)
    if opts.toggle and session.backend is not None and not rec.get("exited"): rec.update(run_toggle(session, game, opts, clock))
    elif opts.toggle and session.backend is not None: rec.update(t_ok=0, t_method="key", t_frame=0, t_focus=0, t_dx=None, t_dy=None, t_centred=0)
    rec.update(wm=wm, build=build, screen=screen, run=run)
    rec.setdefault("dx", None); rec.setdefault("dy", None)
    if rec.get("exited"): rec.setdefault("splash_dx", None); rec.setdefault("post_dx", None)
    return geometry.apply(rec, opts.tol)
