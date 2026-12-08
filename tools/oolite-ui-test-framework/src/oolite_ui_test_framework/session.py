"""Sessions: start/stop a display server + window manager (or compositor) from a registry entry, with a readiness check."""
import glob
import os
import re
import subprocess
import time

from . import fakeinput, preconditions, window_probes


class SessionError(RuntimeError):
    """Hard failure: the environment could not be started (asserted by the tests, not recorded as a measurement)."""


def parse_screen(screen):
    """'3840x1080' -> (3840, 1080); '2head' -> (3840, 1080)."""
    if screen == "2head": return 3840, 1080
    m = re.fullmatch(r"(\d+)x(\d+)", screen or "")
    if not m: raise SessionError("bad screen '%s' (use WxH or 2head)" % screen)
    return int(m[1]), int(m[2])


DUMMY_CONF = """Section "Device"
  Identifier "d"
  Driver "dummy"
  VideoRam 256000
EndSection
Section "Screen"
  Identifier "s"
  Device "d"
  DefaultDepth 24
  SubSection "Display"
    Depth 24
    Virtual 3840 1080
  EndSubSection
EndSection
"""


STATE_FILE = "/tmp/uitest/state.env"   # where the stage scripts hand over their variables (stages/common/lib.sh)


def read_state(path=STATE_FILE, run=subprocess.run):
    """{name: value} of the `export NAME=value` lines in a stages state file, with bash's own reading of the quoting."""
    try: names = re.findall(r"^export ([A-Za-z_][A-Za-z0-9_]*)=", open(path).read(), re.M)
    except OSError as e: raise SessionError("cannot read the stages state file %s (%s): `stage.sh start` writes it" % (path, e.strerror))
    if not names: return {}
    r = run(["bash", "-c", 'set +u; . "$1" || exit 1; shift; for n; do printf "%s\\0" "${!n}"; done', "bash", path] + names, capture_output=True)
    if r.returncode != 0: raise SessionError("bash cannot read the stages state file %s: %s" % (path, r.stderr.decode(errors="replace").strip()[-200:]))
    vals = r.stdout.decode(errors="replace").split("\0")[:len(names)]
    return dict(zip(names, vals))


def plan(env, has_backend, display, render_ok=True):
    """What start() builds for `env`, without starting anything: {"probes": probe names kept, in order; "backend": the backend
    start() picks after the probes ("x", "kwin", "sway", "weston", "gnome"), or None when the desktop's start already made one
    (`has_backend`) or none applies; "hooks": what runs after the compositor is up; "injector": the key injector binary, or None
    for xdotool}. `display`: an X display is set. `render_ok`: the environment's render device is there (a bool, or a callable
    asked only when it matters). tests/test_plan.py pins the answer for every environment (#111)."""
    backend = "pre" if has_backend else None; probes = []
    for name, _ in env.probe_specs:
        if name == "x11" and backend is None:
            if not display: continue
            backend = "x"
        probes.append(name)
    native = env.kind == "wayland" and env.session == "Wayland native"
    # no X display: find, place and grab the window through KWin. Not on the host (ScreenShot2 is permission-checked there), and not
    # without a render device (KWin would crash on the first grab; the render_device precondition test says so instead)
    if backend is None and native and "kwin" in probes and (render_ok() if callable(render_ok) else render_ok): backend = "kwin"
    # the same for sway: the window from its tree, screenshots with grim (wlroots screencopy)
    if backend is None and native and "sway" in probes: backend = "sway"
    # weston with a VNC seat: the window from its scene graph, screenshots through the VNC injector (#53)
    if backend is None and native and "weston" in probes and env.keys == "vnc": backend = "weston"
    if backend is None and "gnome" in probes: backend = "gnome"
    hooks = ["weston-keyboard-log"] if env.kind == "wayland" and env.keys == "vnc" and any(n == "weston" for n, _ in env.probe_specs) else []
    return {"probes": probes, "backend": None if backend == "pre" else backend, "hooks": hooks, "injector": fakeinput.BINARIES.get(env.keys)}


class Session:
    def __init__(self, env, screen="3840x1080", sleep=time.sleep, log_dir="/tmp", probe_kw=None, helper=None):
        self.env = env; self.screen = screen; self.sleep = sleep; self.log_dir = log_dir; self.probe_kw = probe_kw or {}; self.helper = helper
        self.w, self.h = (0, 0) if env.kind == "host" else parse_screen(screen)
        self.procs = []; self.probes = []; self.backend = None; self.primary = None; self.version = ""
        self.saved = dict(os.environ)
        self.game_env = {}
        self.repeat_was = None   # host: the desktop's key repeat before the run, put back by stop()

    # ---- helpers
    def _popen(self, cmd, log):
        p = subprocess.Popen(cmd, shell=isinstance(cmd, str), stdout=open(os.path.join(self.log_dir, log), "w"), stderr=subprocess.STDOUT,
                             env=dict(os.environ), start_new_session=True)
        self.procs.append(p); return p

    def _run(self, cmd):
        return subprocess.run(cmd, shell=isinstance(cmd, str), capture_output=True, text=True, env=dict(os.environ)).stdout

    def _tail(self, log):
        try: return "".join(open(os.path.join(self.log_dir, log), errors="replace").readlines()[-3:])
        except OSError: return ""

    # ---- X server
    def _start_x_server(self):
        os.environ["DISPLAY"] = ":9"
        if self.screen == "2head":
            with open("/tmp/dummy.conf", "w") as f: f.write(DUMMY_CONF)
            self._popen("Xorg :9 -config /tmp/dummy.conf -noreset", "xorg.log"); self.sleep(4)
            mode = self._run("cvt 1920 1080 60").splitlines()[1].replace("Modeline ", "").replace('"', "").split()
            for c in (["xrandr", "--newmode"] + mode, ["xrandr", "--addmode", "DUMMY0", mode[0]], ["xrandr", "--addmode", "DUMMY1", mode[0]],
                      ["xrandr", "--fb", "3840x1080", "--output", "DUMMY0", "--mode", mode[0], "--pos", "0x0",
                       "--output", "DUMMY1", "--mode", mode[0], "--pos", "1920x0", "--primary"]):
                subprocess.run(c, capture_output=True, env=dict(os.environ))
        else:
            self._popen("Xvfb :9 -screen 0 %dx%dx24 +extension RANDR" % (self.w, self.h), "xvfb.log"); self.sleep(2)

    # ---- start
    def start(self):
        e = self.env
        if e.kind == "x11":
            os.environ["XDG_SESSION_TYPE"] = "x11"
            self._start_x_server()
            self._start_cmds()
            self.backend = window_probes.x_backend(dict(os.environ))
            self.sleep(e.settle)
            chk = None
            for _ in range(e.ready_timeout):
                chk = self.backend.wm_check()
                if chk: break
                self.sleep(1)
            if not chk: raise SessionError("%s failed to start (no _NET_SUPPORTING_WM_CHECK): %s" % (e.name, self._tail("wm.log")))
            self.sleep(e.settle_after)
            # A held key is then ONE press. With autorepeat each repeat is a release + press pair: the game takes every pair as a new
            # press (its own 0.2 s repeat never applies), and pairs queued during a slow frame move the menu after the key is released.
            # Set after the WM is up, which may apply its own repeat settings.
            self.backend.autorepeat_off()
            self.game_env = {"SDL_VIDEODRIVER": "x11"}
            self.primary = window_probes.primary_monitor(self.backend.monitors())
        elif e.kind == "wayland":
            rt = "/tmp/xdg"; os.makedirs(rt, exist_ok=True); os.chmod(rt, 0o700)
            os.environ.update({"XDG_RUNTIME_DIR": rt, "XDG_SESSION_TYPE": "wayland", "WAYLAND_DISPLAY": "wl0"})
            os.environ.update(e.env)
            for path, text in e.files.items():
                path = os.path.expanduser(path); os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
                with open(path, "w") as f: f.write(text.format(w=self.w, h=self.h))
            self._start_cmds()
            sock = os.path.join(rt, e.ready_socket)
            for _ in range(30):
                if os.path.exists(sock): break
                self.sleep(0.5)
            self.sleep(e.settle)
            if not os.path.exists(sock): raise SessionError("%s failed to start (no wayland socket %s): %s" % (e.name, e.ready_socket, self._tail("wm.log")))
            for c in e.post_start: self._run(c)
            if e.keys == "vnc": self._connect_vnc_seat()
            if "weston-keyboard-log" in plan(e, self.backend is not None, bool(os.environ.get("DISPLAY")))["hooks"]: self._weston_keyboard_log()
            self.primary = (0, 0, self.w, self.h)
            if e.session == "XWayland":
                disp = None
                for _ in range(20):
                    skip = {"77", os.environ.get("UITEST_HOST_DISPLAY", "").lstrip(":")}   # headed: the host's socket is mounted here too
                    xs = sorted(x[1:] for x in os.listdir("/tmp/.X11-unix") if re.fullmatch(r"X\d+", x) and x[1:] not in skip) if os.path.isdir("/tmp/.X11-unix") else []
                    if xs: disp = xs[0]; break
                    self.sleep(0.5)
                if disp is None: raise SessionError("%s: no XWayland display appeared" % e.name)
                os.environ["DISPLAY"] = ":" + disp
                xa = glob.glob(os.path.join(rt, ".mutter-Xwaylandauth.*"))
                if xa: os.environ["XAUTHORITY"] = xa[0]
                self.game_env = {"SDL_VIDEODRIVER": "x11"}
            else:
                os.environ.pop("DISPLAY", None)
                self.game_env = {"SDL_VIDEODRIVER": "wayland"}
        elif e.kind == "stages":
            self._start_stages()
        else:   # host: the live desktop, nothing is started
            self.game_env = {"SDL_VIDEODRIVER": "wayland" if e.session == "Wayland native" else "x11"}
            if os.environ.get("DISPLAY") and e.session != "Wayland native":
                self.backend = window_probes.HelperBackend(self.helper) if self.helper else window_probes.x_backend(dict(os.environ))
                self.primary = window_probes.primary_monitor(self.backend.monitors())
                # as in the X11 sessions: a held key must be one press. This is the user's own desktop, so stop() switches it back on
                self.repeat_was = self.backend.autorepeat_on()
                if self.repeat_was: self.backend.autorepeat_off()
        if e.version_cmd:
            m = re.search(e.version_re, self._run(e.version_cmd + " 2>&1") or "")
            self.version = m[0] if m else ""
        self._make_probes()
        if self.backend is None:
            choice = plan(e, False, bool(os.environ.get("DISPLAY")), lambda: preconditions.render_device(e) is None)["backend"]
            probe = {p.name: p for p, _ in self.probes}.get(choice)
            if choice == "kwin": self.backend = window_probes.KWinBackend(probe, dict(os.environ))
            elif choice == "sway": self.backend = window_probes.SwayBackend(probe, dict(os.environ))
            elif choice == "weston": self.backend = window_probes.WestonBackend(probe, dict(os.environ))
            elif choice == "gnome": self.backend = window_probes.GnomeBackend(probe)
        if e.session == "XWayland" and self.backend is not None and e.kind != "stages":
            # XWayland generates the key repeat itself (from KWin's fake-input keys too), as release + press pairs: off, as in the X11 sessions
            self.backend.autorepeat_off()
        if e.headed and self.backend is not None:   # the host window manager may resize KWin's window: the output is what XWayland reports
            self.primary = window_probes.primary_monitor(self.backend.monitors()) or self.primary
        return self

    def _stage(self, *args, log=None, timeout=180):
        """Run `stage.sh ARGS` (stages/bin/stage.sh) -> CompletedProcess; its output also goes to <log_dir>/stage-<log>.log."""
        cmd = [os.path.join(os.environ.get("UITEST_STAGES", "/stages"), "bin", "stage.sh")] + list(args)
        try: r = subprocess.run(cmd, capture_output=True, text=True, env=dict(os.environ), timeout=timeout)
        except subprocess.TimeoutExpired: raise SessionError("`stage.sh %s` did not finish in %d s" % (" ".join(args), timeout))
        except OSError as e: raise SessionError("cannot run %s (%s): UITEST_STAGES must be the stages/ folder" % (cmd[0], e.strerror))
        if log:
            with open(os.path.join(self.log_dir, "stage-%s.log" % log), "w") as f: f.write(r.stdout + r.stderr)
        return r

    def _start_stages(self):
        """kind stages: the desktop from `stage.sh start` (stages/), its variables from the state file it writes. The game is started by
        the framework (scenarios.Game), with SDL's video driver from the environment's `game`."""
        e = self.env
        for v in ("UITEST_STAGES", "UITEST_DISTRO", "UITEST_DESKTOP", "UITEST_SESSION"):
            if not os.environ.get(v): raise SessionError("%s is not set: kind stages runs in the container uitest starts for it, which sets it" % v)
        os.environ["UITEST_SCREEN"] = "%dx%d" % (self.w, self.h)
        os.environ["UITEST_GAME_EXTERNAL"] = "1"   # observe.sh: the game is ours, not one `stage.sh launch-linux` started
        r = self._stage("start", log="start")
        if r.returncode != 0:
            raise SessionError("`stage.sh start` failed (exit %d): %s" % (r.returncode, (r.stderr.strip() or r.stdout.strip())[-400:]))
        os.environ.update(read_state(os.environ.get("UITEST_STATE", STATE_FILE)))
        os.environ.pop("SDL_VIDEODRIVER", None)
        self.game_env = {"SDL_VIDEODRIVER": "x11"} if e.game == "x11" else {}
        self.primary = (0, 0, self.w, self.h)

    def grab_screen(self):
        """(w, h, rgb) of the whole compositor output including its decorations: KWin's window on the host display (headed only), else None."""
        host = os.environ.get("UITEST_HOST_DISPLAY")
        if not self.env.headed or not host: return None
        env = dict(os.environ, DISPLAY=host)
        if os.environ.get("UITEST_HOST_XAUTHORITY"): env["XAUTHORITY"] = os.environ["UITEST_HOST_XAUTHORITY"]
        pid = self._run("pgrep -x kwin_wayland").split()
        ids = subprocess.run(["xdotool", "search", "--pid", pid[0]], capture_output=True, text=True, env=env).stdout.split() if pid else []
        if not ids: return None
        saved = os.environ.get("XAUTHORITY"); os.environ["XAUTHORITY"] = env.get("XAUTHORITY", "")   # python-xlib reads the cookie from os.environ
        try: return window_probes.XlibBackend(env).grab(int(ids[0]))
        except Exception: return None
        finally:
            if saved is None: os.environ.pop("XAUTHORITY", None)
            else: os.environ["XAUTHORITY"] = saved

    def _start_cmds(self):
        for c in self.env.start:
            self._popen(c.format(w=self.w, h=self.h), "wm.log")

    def _connect_vnc_seat(self):
        """weston's VNC backend makes a seat for each VNC client and removes it when the client leaves. weston-desktop-shell then fails
        on the vanished wl_seat global and weston quits (#53). So the one injector connects here, before the game starts, and stays
        connected for the whole session; nothing else connects."""
        fakeinput.select("vnc")
        try: fakeinput.send("ping")
        except (OSError, RuntimeError) as ex: raise SessionError("%s: cannot connect to weston's VNC backend: %s (wm.log: %s)" % (self.env.name, ex, self._tail("wm.log")))

    def _weston_keyboard_log(self):
        """weston's protocol log, kept to its wl_keyboard enter and leave lines: the only record of which window has the keyboard (the
        scene graph has none). The weston probe reads it through UITEST_WESTON_KEYBOARD_LOG (#53)."""
        path = os.path.join(self.log_dir, "weston-keyboard.log")
        self._popen("weston-debug proto | grep --line-buffered -E 'wl_keyboard@[0-9]+\\.(enter|leave)\\('", "weston-keyboard.log")
        os.environ["UITEST_WESTON_KEYBOARD_LOG"] = path

    def _make_probes(self):
        env = dict(os.environ); self.probes = []
        keep = plan(self.env, self.backend is not None, bool(env.get("DISPLAY")))["probes"]
        for name, fields in self.env.probe_specs:
            if name not in keep: continue   # x11 with no display and no backend yet
            if name == "x11" and self.backend is None: self.backend = window_probes.x_backend(env)
            self.probes.append((window_probes.make_probe(name, env, backend=self.backend, **(self.probe_kw if name == "ask" else {})), fields))

    # ---- observation
    def observe(self, cheap_only=False):
        """Merge the probes (first non-None field wins, restricted by 'name:fields'). None if the window is not there."""
        res = window_probes.Obs(); seen = False
        for p, fields in self.probes:
            if cheap_only and not p.cheap: continue
            if cheap_only:
                o = p.quick_observe()
            elif p.name == "ask":
                miss = [f for f in ("framed", "focused", "centred") if getattr(res, f) is None]
                o = p.observe(missing=miss)
            else:
                o = p.observe()
            if o is None: continue
            seen = True; res.merge(o, fields)
        return res if seen else None

    def window_present(self, game):
        if self.backend is not None and any(p.name == "x11" for p, _ in self.probes): return self.backend.find_window() is not None
        return game.alive()

    def window_id(self):
        return self.backend.find_window() if self.backend else None

    def _injected(self):
        """Keys and the mouse go through a Wayland injector (fakeinput.py), not XTEST."""
        if self.env.keys not in fakeinput.BINARIES: return False
        fakeinput.select(self.env.keys); return True

    def send_key(self, key, window=None):
        if self._injected(): return fakeinput.tap(key)
        (self.backend or window_probes.XToolsBackend(dict(os.environ))).send_key(key, window)

    def key_down(self, key):
        if self._injected(): return fakeinput.key_down(key)
        (self.backend or window_probes.XToolsBackend(dict(os.environ))).key_down(key)

    def key_up(self, key):
        if self._injected(): return fakeinput.key_up(key)
        (self.backend or window_probes.XToolsBackend(dict(os.environ))).key_up(key)

    # ---- mouse (XTEST through xdotool, or KWin fake-input where the keys need it)
    def mouse_ok(self):
        return not self.env.mouse_na

    def mouse_move(self, x, y):
        """Put the pointer at (x, y) in the game window's own pixels, the same coordinates as a screenshot of it. Fails as a
        PRECONDITION if that point is off the screen (a window larger than the screen) or, for fake-input, the window cannot be found."""
        g = self.backend.abs_geom(self.window_id()) if self.backend is not None and hasattr(self.backend, "abs_geom") else None
        if g: preconditions.check("point_on_screen", preconditions.point_on_screen(g[0] + x, g[1] + y, self.primary))
        if self._injected():   # fake-input takes output coordinates: the window's position on the output plus (x, y)
            preconditions.check("window_position_known", None if g else "cannot find the game window's position on the screen, which fake-input clicks need")
            return fakeinput.mouse_move(g[0] + x, g[1] + y)
        (self.backend or window_probes.XToolsBackend(dict(os.environ))).mouse_move(self.window_id(), x, y)

    def mouse_down(self):
        if self._injected(): return fakeinput.mouse_down()
        (self.backend or window_probes.XToolsBackend(dict(os.environ))).mouse_down()

    def mouse_up(self):
        if self._injected(): return fakeinput.mouse_up()
        (self.backend or window_probes.XToolsBackend(dict(os.environ))).mouse_up()

    def stop(self):
        if self.repeat_was and self.backend is not None: self.backend.autorepeat_restore()
        if hasattr(self.backend, "close"): self.backend.close()
        if self._injected(): fakeinput.close()
        for p, _ in self.probes: p.close()
        if self.env.kind == "stages":
            try: self._stage("tidyup", "--all", log="tidyup", timeout=60)
            except SessionError: pass   # stopping: the container goes away next anyway
        for p in reversed(self.procs):
            try: os.killpg(p.pid, 15)
            except (OSError, ProcessLookupError): pass
        self.sleep(1)
        for p in self.procs:
            try: os.killpg(p.pid, 9)
            except (OSError, ProcessLookupError): pass
        os.environ.clear(); os.environ.update(self.saved)
