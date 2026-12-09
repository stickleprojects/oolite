"""KWin (X11 or Wayland), through its scripting D-Bus API: read-only scripts, one per observation, plus a watcher kept loaded. On
native Wayland the window is grabbed with ScreenShot2, and keys and the mouse go through fake-input (keys = "fakeinput")."""
import os
import re
import shutil
import subprocess
import tempfile
import time

from .common import CaptureBackend, Obs, Plugin, Probe, asked, crop_rgba, native_wayland, parse_shot_meta, sh



KWIN_ROW_JS = r"""
function ooMatch(w) { return /oolite/i.test(w.resourceClass + " " + w.resourceName + " " + w.caption); }
function ooRow(w) {
  var g = w.frameGeometry, c = w.clientGeometry, o = "NA NA NA NA";
  try { var q = w.output.geometry; o = Math.round(q.x) + " " + Math.round(q.y) + " " + Math.round(q.width) + " " + Math.round(q.height); } catch (e2) {}
  return (w.noBorder ? 0 : 1) + " " + (w.active ? 1 : 0) + " " + Math.round(g.x) + " " + Math.round(g.y) + " " + Math.round(g.width) + " " + Math.round(g.height) + " " + o +
      " " + Math.round(c.x) + " " + Math.round(c.y) + " " + Math.round(c.width) + " " + Math.round(c.height) + " " + (w.fullScreen ? 1 : 0);
}
"""



KWIN_SCRIPT = KWIN_ROW_JS + r"""
var r = "none";
try {
  var l = workspace.windowList();
  for (var i = 0; i < l.length; i++) { if (ooMatch(l[i])) r = "OOPROBE " + ooRow(l[i]); }
} catch (e) { r = "ERR " + e; }
callDBus("org.oolite.probe", "/p", "org.oolite.probe", "report", r);
"""



# Stays loaded for the whole session: reports the newest oolite window each time one appears, goes, moves, resizes or changes focus or
# full-screen state, so a window that lives for less than a probe round trip (the splash, #46) is still seen. "OOWATCH none" = no window.
KWIN_WATCH_SCRIPT = KWIN_ROW_JS + r"""
function ooSend(gone) {
  var r = "OOWATCH none";
  try {
    var l = workspace.windowList();
    for (var i = 0; i < l.length; i++) { if (l[i] !== gone && ooMatch(l[i])) r = "OOWATCH " + ooRow(l[i]); }
  } catch (e) { r = "OOWATCH ERR " + e; }
  callDBus("org.oolite.probe", "/p", "org.oolite.probe", "watch", r);
}
function ooHook(w) {
  if (!ooMatch(w)) return;
  var f = function () { ooSend(null); };
  try { w.frameGeometryChanged.connect(f); w.activeChanged.connect(f); w.fullScreenChanged.connect(f); } catch (e) {}
  ooSend(null);
}
workspace.windowList().forEach(ooHook);
workspace.windowAdded.connect(ooHook);
workspace.windowRemoved.connect(function (w) { if (ooMatch(w)) ooSend(w); });
"""



def parse_kwin_row(row):
    """'fr fo x y w h [ox oy ow oh [cx cy cw ch [fs]]]' -> Obs (output, client geometry and full-screen state optional; the output may be NA)."""
    f = row.split()
    if len(f) < 6: return None
    o = Obs(framed=int(f[0]), focused=int(f[1]), outer=(int(f[2]), int(f[3]), int(f[4]), int(f[5])), source="compositor")
    if len(f) >= 10 and all(re.fullmatch(r"-?\d+", x) for x in f[6:10]):
        o.mon = (int(f[6]), int(f[7]), int(f[8]), int(f[9]))
    if len(f) >= 14 and all(re.fullmatch(r"-?\d+", x) for x in f[10:14]):
        o.client = (int(f[10]), int(f[11]), int(f[12]), int(f[13]))
    if len(f) >= 15 and f[14] in ("0", "1"): o.fullscreen = int(f[14])
    return o



class KWinProbe(Probe):
    """KWin scripting over D-Bus. The script's callDBus goes to a service that does not exist; dbus-monitor sees the call.
    A full observe() costs about `settle` s, too slow for the startup sampling, so a watcher script (KWIN_WATCH_SCRIPT) stays loaded and
    quick_observe() reads its latest report from the dbus-monitor log; the probe is cheap only if the watcher loaded."""
    name = "kwin"

    def __init__(self, env=None, settle=0.7, watch=True):
        self.env = env; self.settle = settle; self.ok = bool(shutil.which("dbus-send") and shutil.which("dbus-monitor"))
        self.mon = None; self.proc = None; self.js = None; self.watch_js = None; self.watch_sid = None
        if self.ok:
            fd, self.js = tempfile.mkstemp(suffix=".js"); os.write(fd, KWIN_SCRIPT.encode()); os.close(fd)
            fd2, self.mon = tempfile.mkstemp(); os.close(fd2)
            self.proc = subprocess.Popen(["dbus-monitor"], env=env, stdout=open(self.mon, "w"), stderr=subprocess.STDOUT)
            if watch:
                fd3, self.watch_js = tempfile.mkstemp(suffix=".js"); os.write(fd3, KWIN_WATCH_SCRIPT.encode()); os.close(fd3)
                time.sleep(0.3)   # let dbus-monitor attach before the watcher's first report
                sid = "kw%d" % int(time.time() * 1000)
                if self._run_script(self.watch_js, sid): self.watch_sid = sid
        self.cheap = self.watch_sid is not None

    def _run_script(self, js, sid):
        out = sh(["dbus-send", "--session", "--print-reply", "--dest=org.kde.KWin", "/Scripting", "org.kde.kwin.Scripting.loadScript",
                  "string:" + js, "string:" + sid], self.env)
        m = re.search(r"int32 (\d+)", out)
        if not m: return False
        sh(["dbus-send", "--session", "--print-reply", "--dest=org.kde.KWin", "/Scripting/Script" + m[1], "org.kde.kwin.Script.run"], self.env)
        return True

    def _unload(self, sid):
        sh(["dbus-send", "--session", "--print-reply", "--dest=org.kde.KWin", "/Scripting", "org.kde.kwin.Scripting.unloadScript", "string:" + sid], self.env)

    def _count(self):
        try: return open(self.mon, errors="replace").read().count("OOPROBE")
        except OSError: return 0

    def quick_observe(self):
        """The watcher's latest report: None if no oolite window is there (or none has been seen yet), Obs() if the watcher failed."""
        try: ln = [x for x in open(self.mon, errors="replace").read().splitlines() if "OOWATCH" in x]
        except OSError: return Obs()
        if not ln: return None
        row = ln[-1].split("OOWATCH", 1)[1].strip().rstrip('"')
        if row == "none": return None
        return parse_kwin_row(row) or Obs()

    def observe(self, missing=None):
        if not self.ok: return Obs()
        n0 = self._count(); sid = "kp%d" % int(time.time() * 1000)
        if not self._run_script(self.js, sid): return Obs()
        time.sleep(self.settle)
        row = ""
        if self._count() != n0:
            ln = [x for x in open(self.mon, errors="replace").read().splitlines() if "OOPROBE" in x][-1]
            row = ln.split("OOPROBE", 1)[1].strip().rstrip('"')
        self._unload(sid)
        return (parse_kwin_row(row) if row else None) or Obs()

    def close(self):
        if self.watch_sid: self._unload(self.watch_sid); self.watch_sid = None
        if self.proc: self.proc.terminate()
        for f in (self.js, self.mon, self.watch_js):
            if f:
                try: os.unlink(f)
                except OSError: pass



def kwin_capture(env=None, timeout=15):
    """The whole KWin workspace through D-Bus org.kde.KWin.ScreenShot2 (needs KWIN_SCREENSHOT_NO_PERMISSION_CHECKS=1 on kwin_wayland and
    a render device: /dev/udmabuf or a GPU node, KDE 527906). KWin writes the raw image into the pipe we pass as the handle.
    -> (data, meta) or None."""
    import threading
    r, w = os.pipe(); chunks = []
    reader = threading.Thread(target=lambda: chunks.extend(iter(lambda: os.read(r, 1 << 20), b"")), daemon=True); reader.start()
    try:
        p = subprocess.run(["gdbus", "call", "--session", "--dest", "org.kde.KWin", "--object-path", "/org/kde/KWin/ScreenShot2",
                            "--method", "org.kde.KWin.ScreenShot2.CaptureWorkspace", "{}", str(w)],
                           pass_fds=(w,), env=env, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired):
        p = None
    finally:
        os.close(w)
    reader.join(timeout); os.close(r)
    meta = parse_shot_meta(p.stdout) if p is not None and p.returncode == 0 else None
    return (b"".join(chunks), meta) if meta else None



class KWinBackend(CaptureBackend):
    """Native Wayland under KWin, where there is no X display: the game window is found and placed through the KWin probe, and grabbed
    with ScreenShot2 (the workspace, cropped to the game's client area, like the X11 grab). Keys and the mouse go through fake-input."""
    def __init__(self, probe, env=None, max_age=1.0, clock=time.monotonic, capture=kwin_capture):
        super().__init__(probe, env, max_age, clock, capture)

    def grab_area(self, box):
        """(width, height, rgb bytes) of box (x, y, w, h) as drawn on screen, or None: the workspace grabbed, then cropped."""
        shot = self.capture(self.env)
        if not shot: return None
        data, meta = shot; s = meta["scale"]
        return crop_rgba(data, meta, tuple(int(round(v * s)) for v in box))


PLUGIN = Plugin(
    name="kwin", make_probe=lambda env, backend, **kw: KWinProbe(env), sees_window_state=True,
    # no X display: find, place and grab the window through KWin. Not on the host (ScreenShot2 is permission-checked there), and not
    # without a render device (KWin would crash on the first grab; the render_device precondition test says so instead)
    make_backend=KWinBackend, backend_applies=lambda env, render_ok: native_wayland(env) and asked(render_ok),
    injectors={"fakeinput": "uitest-fakeinput"})
