"""Host side of uitest: needs only python3 stdlib and docker. Three layers, each usable alone:
  tests      pytest + the plugin, against ONE AppImage in ONE environment (run inside the containers);
  run        `uitest run LABEL:APPIMAGE`: the coordinator. Builds images, runs the tests in each environment x screen, collects one result
             set (<name>.raw with a SET header, .md, -env.txt, .shots/, .logs/). It never compares;
  compare    `uitest compare --control SET --candidate SET`: verdicts (FIXED / REGRESSED ...) from result sets made by separate runs.
  coverage   `uitest coverage RAW...`: writes what was tested where (the desktop matrix) into docs/coverage.md (#99).
  tests      `uitest tests`: lists the game's tests with their matrix column, windows and smoke flag, and where each was set (#109).
`uitest A:path B:path` (several builds) still works: it runs each build, then compares them. Host mode (--host) runs the same pytest tests
ON THE HOST (the game uses the host's libraries and drivers), with pytest from a venv of its own (.venv-host/, made on first use); X is
measured by a helper container sharing the live X display. Without that venv only the startup checks run, and the report says so."""
import argparse
import contextlib
import hashlib
import io
import json
import datetime
import os
import stat
import shutil
import socket
import re
import shlex
import subprocess
import sys
import tempfile
import time

from . import envinfo, raw_results, registry, scenarios, report
from .session import Session, SessionError

PKG = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))      # the framework folder (holds src/, docker/, environments.toml)
GAME_TESTS = os.path.join(os.path.dirname(os.path.dirname(PKG)), "tests", "ui")             # the tests of the game: tests/ui/ at the repo root
TIMED_OUT = -1000   # Runner.follow's returncode when it stopped a pytest that ran past --cell-timeout
DEFAULT_ENVS = "marco,openbox,xfwm4,muffin,kwin,mutter"
WAYLAND_ENVS = "kwin-xwayland,kwin-native,sway-xwayland,sway-native,mutter-xwayland,mutter-native,weston-xwayland,weston-native"


QUICK_TESTS = "game_launches,title_menu_is_displayed"   # --quick: the shared launch plus one title-menu launch per environment
HOST_VENV = os.path.join(PKG, ".venv-host")   # host mode's pytest; never installed into the host's own python
HOST_PYTEST = "pytest==9.0.2"


def give_back_output(name, uid=None, gid=None):
    """Container command prefix: run the rest under dbus-run-session, then chown this run's output (/out/<name>.*) to the host user,
    so results/ never holds root-owned files. The containers stay root (window managers and dbus expect it)."""
    uid = os.getuid() if uid is None else uid; gid = os.getgid() if gid is None else gid
    script = 'dbus-run-session -- "$@"; rc=$?; chown -R %d:%d /out/%s.* 2>/dev/null; exit $rc' % (uid, gid, shlex.quote(name))
    return ["sh", "-c", script, "sh"]

def test_selector(names):
    """'has_frame, test_gets_focus' -> pytest -k expression 'test_has_frame or test_gets_focus' ('' = all tests)."""
    ids = []
    for n in (x.strip() for x in (names or "").split(",")):
        if n: ids.append(n if n.startswith("test_") else "test_" + n)
    return " or ".join(ids)


def known_tests(folder=None):
    """The game's test names (test_*) defined in tests/ui, for checking --tests."""
    out = set()
    for root, _, files in os.walk(folder or GAME_TESTS):
        for f in files:
            if f.startswith("test_") and f.endswith(".py"):
                with open(os.path.join(root, f)) as fh:
                    out.update(re.findall(r"^def (test_\w+)\(", fh.read(), re.M))
    return out


def unknown_tests(names, folder=None):
    """The names in a --tests list that are not tests in tests/ui (with test_ added where it was left out). A name that matches nothing
    would otherwise be dropped without a word by pytest -k, and the run would pass on the tests that remain (#94)."""
    known = known_tests(folder)
    return [n for n in test_selector(names).split(" or ") if n and n not in known]


EXIT_PASS, EXIT_FAIL, EXIT_ERROR = 0, 1, 2   # stable, documented in the README
_QUIET = False


def say(*a):
    if not _QUIET: print(raw_results.stamp(), *a)


def _die(msg):
    print("uitest: " + msg, file=sys.stderr); raise SystemExit(2)


def docker_state():
    """(usable, reason)."""
    if not shutil.which("docker"): return False, "docker missing"
    try:
        if subprocess.run(["docker", "info"], capture_output=True, timeout=60).returncode != 0:
            return False, "docker daemon not reachable (not running, or no permission: try the docker group)"
    except (OSError, subprocess.SubprocessError):
        return False, "docker not usable"
    return True, ""


def parse_build(b):
    """'label:path' -> (label, realpath), or exit 2."""
    label, _, path = b.partition(":")
    if not label or not path or not os.path.isfile(path): _die("AppImage not found or bad label:path '%s'" % b)
    path = os.path.realpath(path)
    bad = private_entries(os.path.dirname(path))
    if bad: _die("the AppImage's folder %s has %s that other users cannot read. Each run copies that folder (game data may sit beside "
                 "the AppImage), and the GNOME stages copy it as another user, so every test there would fail. Give the AppImage a folder "
                 "of its own, or make the folder readable (chmod -R o+rX)" % (os.path.dirname(path), ", ".join(bad[:3]) + (" ..." if len(bad) > 3 else "")))
    return label, path


def private_entries(folder):
    """What Game.start copies from an AppImage's folder (everything but *.AppImage) that other users cannot read: a file without o+r,
    a folder without o+rx. Paths relative to the folder."""
    bad = []
    for n in sorted(os.listdir(folder)):
        if n.endswith(".AppImage"): continue
        top = os.path.join(folder, n)
        for p in [top] + ([os.path.join(d, x) for d, ds, fs in os.walk(top) for x in ds + fs] if os.path.isdir(top) and not os.path.islink(top) else []):
            try: m = os.lstat(p).st_mode
            except OSError: continue
            if stat.S_ISLNK(m): continue
            if (stat.S_ISDIR(m) and (m & 0o005) != 0o005) or (not stat.S_ISDIR(m) and not m & 0o004):
                bad.append(os.path.relpath(p, folder) + ("/" if stat.S_ISDIR(m) else ""))
            if len(bad) > 3: return bad
    return bad


def parse_notes(a, labels, flag="--note"):
    """--note (or --source) LABEL=TEXT, repeatable -> {label: text}. An unknown label or a missing TEXT stops the run."""
    notes = {}
    for n in getattr(a, flag[2:]):
        k, _, v = n.partition("=")
        if not v: _die("%s needs LABEL=TEXT, got '%s'" % (flag, n))
        if k not in labels: _die("%s for unknown label '%s'" % (flag, k))
        notes[k] = v
    return notes


def build_source(a, label, path):
    """Where this build's AppImage came from, for the report's Evidence (#112): --source LABEL=TEXT if given, else what `uitest
    fetch` wrote next to it, else that it is a local file, without its path, which means nothing to a reader elsewhere and shows the
    tester's folders. -> {"text": ..., "url": ...}."""
    from . import fetch
    given = next((v for k, _, v in (n.partition("=") for n in getattr(a, "source", None) or ()) if k == label and v), None)   # main() checked them
    if given: return {"text": given, "url": given if given.startswith(("https://", "http://")) else ""}
    return fetch.read_source(path) or {"text": "a local file; its source was not given (--source)", "url": ""}   # no path: reports go upstream


def safe_name(name):
    return "".join(c if c.isalnum() or c in "+-_." else "_" for c in name)


def output_stem(a, default):
    """(out dir, name) from --report PATH, else --out / --name, else results/<default>."""
    if a.report:
        md = os.path.abspath(a.report); return os.path.dirname(md), safe_name(os.path.basename(md)[:-3] if md.endswith(".md") else os.path.basename(md))
    return os.path.abspath(a.out or os.path.join(PKG, "results")), safe_name(a.name or default)


def stamp():
    return datetime.datetime.now().strftime("%Y%m%d-%H%M%S")


def purpose_of(a):
    if a.desc_file:
        try: return open(a.desc_file, encoding="utf-8").read().strip()
        except OSError as e: _die("cannot read --desc-file: %s" % e)
    text = (a.desc or "").strip()
    if a.tests:   # a partial run must never be read as a full pass
        text = (text + "\n\n" if text else "") + "PARTIAL RUN: only these tests ran: %s%s" % (test_selector(a.tests).replace(" or ", ", "), " (--quick)" if a.quick else "")
    return text



class Runner:
    """The coordinator for ONE AppImage: every requested environment x screen, one result set. It never compares."""
    def __init__(self, a, build, name=None, note="", role=None):
        self.a = a; self.role = role   # None, or (side, comparison name, control label) when this build is one side of a comparison (#112)
        self.envs, self.images = registry.load(a.registry or None)
        report.set_registry(self.envs)
        self.label, self.path = build
        self.out, self.name = output_stem(a, "uitest-%s-%s" % (stamp(), self.label))
        if name: self.name = safe_name(name)
        self.stem = os.path.join(self.out, self.name); self.md = self.stem + ".md"; self.parts = self.stem + ".parts"
        os.makedirs(self.parts, exist_ok=True)
        self.raw = self.stem + ".raw"; open(self.raw, "w").close()
        self.purpose = self.read_purpose()
        h = hashlib.sha256()
        with open(self.path, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""): h.update(chunk)
        sha = h.hexdigest()[:12]
        envs = [x for x in a.env.split(",") if x] + (WAYLAND_ENVS.split(",") if a.wayland else []) + (["host"] if a.host else [])
        source = build_source(a, self.label, self.path)
        self.add("SET " + json.dumps({"name": self.name, "label": self.label, "app": self.path, "file": os.path.basename(self.path), "sha256": sha,
                                      "source": source,
                                      "built": datetime.datetime.fromtimestamp(os.path.getmtime(self.path)).isoformat(timespec="seconds"),
                                      "envs": envs, "screens": a.screens.split(","), "runs": a.runs, "toggle": bool(a.toggle),
                                      "tests": a.tests, "uitest_version": self.version(), "made": datetime.datetime.now().isoformat(timespec="seconds")}))
        self.add("PURPOSE " + json.dumps(self.purpose))
        self.add("BUILD " + json.dumps({"label": self.label, "file": os.path.basename(self.path), "sha256": sha, "note": note, "source": source}))
        self.docker_ok, self.docker_why = docker_state()
        self.img_ok = {}
        if not self.docker_ok: say("NOTE: Docker parts will be skipped: " + self.docker_why)

    def read_purpose(self):
        return purpose_of(self.a)

    def add(self, line):
        with open(self.raw, "a") as f: f.write(line + "\n")

    def skip(self, wm, screen, why):
        self.add(raw_results.format_skip(wm, screen, self.label, why))
        say("  skipped %s (%s): %s" % (wm, screen, why))

    def ensure_image(self, image):
        """Build the image if it is missing or was built from other sources: it is labelled with image_hash(), so a change to its
        Dockerfile or to docker/ (e.g. a new injector) rebuilds it rather than running with a stale image."""
        if image in self.img_ok: return self.img_ok[image]
        spec = self.images[image]; tag = spec["tag"]; want = image_hash(spec["dockerfile"])
        r = subprocess.run(["docker", "image", "inspect", "-f", '{{index .Config.Labels "uitest.hash"}}', tag], capture_output=True, text=True)
        ok = r.returncode == 0 and r.stdout.strip() == want
        if not ok:
            log = os.path.join(self.out, "build-%s.log" % tag)
            say("Building Docker image %s (%s; several minutes the first time). Log: %s" % (tag, "its sources changed" if r.returncode == 0 else "first use", log))
            with open(log, "w") as lf:
                ok = subprocess.run(["docker", "build", "--label", "uitest.hash=" + want, "-f", os.path.join(PKG, spec["dockerfile"]), "-t", tag, PKG],
                                    stdout=lf, stderr=subprocess.STDOUT).returncode == 0
            if not ok: say("  image build FAILED (see log)")
        self.img_ok[image] = ok; return ok

    def stages_problem(self, e):
        """kind stages: why the cell cannot run (its stages/ folders, or its image), else ''. Builds the image if needed."""
        from . import stages
        try: stages.check_distro(e.cell[0]); stages.check_cell(*e.cell)
        except stages.StagesError as err: return "%s (environments.toml, env.%s)" % (err, e.name)
        key = "stages:" + stages.image_tag(e.cell[0], e.variant)
        if key not in self.img_ok: self.img_ok[key] = stages.ensure_image(e.cell[0], say, e.variant)
        return "" if self.img_ok[key] else "Docker image %s could not be built" % stages.image_tag(e.cell[0], e.variant)

    def stages_command(self, e, cname, mounts, extra, pytest_cmd):
        """docker run for a kind stages cell. Its image runs as `player`, which cannot write to /out on a host filesystem that ignores
        permissions (NTFS): pytest writes to /tmp/out, and root copies that to /out every 2 s (so <name>.raw still grows during the run)
        and once more at the end, giving the files to the host user."""
        from . import stages
        sync = "sudo cp -r --no-preserve=all /tmp/out/. /out/ 2>/dev/null; sudo chown -R %d:%d /out/%s.* 2>/dev/null" % (os.getuid(), os.getgid(), shlex.quote(self.name))
        script = ('mkdir -p /tmp/out/%s.parts /tmp/out/%s.logs; ( while sleep 2; do %s; done ) & loop=$!; "$@"; rc=$?; kill $loop 2>/dev/null; %s; exit $rc'
                  % (shlex.quote(self.name), shlex.quote(self.name), sync, sync))
        # PATH: the images put /stages/bin first (where `uitest stages` mounts them); here the stages are under /uitest, and their
        # bin holds tools the tests run by name (uitest-shellinput, #45)
        cell = ["-e", "UITEST_STAGES=/uitest/stages", "-e", "PATH=/uitest/stages/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin", "-e", "UITEST_DISTRO=" + e.cell[0], "-e", "UITEST_DESKTOP=" + e.cell[1], "-e", "UITEST_SESSION=" + e.cell[2],
                # each GNOME key and click, with the focus and the key events GNOME Shell saw (uitest-shellinput, #45), next to the test logs
                "-e", "UITEST_SHELLINPUT_LOG=/tmp/out/%s.logs/shellinput-%s.log" % (self.name, e.name),
                # and, at each click, where the X server has the pointer: whether it got past GNOME Shell (#128)
                "-e", "UITEST_POINTER_LOG=/tmp/out/%s.logs/pointer-%s.log" % (self.name, e.name),
                # startup sampling wakes when the X server maps a game window, so a short splash is not missed (#143)
                "-e", "UITEST_X_EVENTS=1"]
        return (["docker", "run", "--rm", "--init", "--name", cname] + mounts + cell + list(extra) + [stages.image_tag(e.cell[0], e.variant)]
                + ["bash", "-c", script, "stages"] + pytest_cmd)

    def pytest_args(self, env, screen, part, app, python="python3", tests="/gametests", reg="/uitest/environments.toml", out="/out"):
        """The pytest command; the defaults are the paths inside the containers, host mode passes the host's own."""
        o = "%s/%s" % (out, self.name)
        c = [python, "-m", "pytest", "-q", "-c", tests + "/pytest.ini", tests, "--rootdir", tests,
             "--ui-registry", reg, "--ui-env", env, "--ui-screen", screen, "--ui-runs", str(self.runs_for(env)),
             "--ui-raw", "%s.parts/%s" % (o, part), "--junitxml", "%s.parts/%s.xml" % (o, part), "--ui-shots", o + ".shots", "--ui-logs", o + ".logs", "--ui-tol", str(self.a.tol)]
        if self.a.toggle: c.append("--ui-toggle")
        if self.a.tests: c += ["-k", test_selector(self.a.tests)]
        if getattr(self.a, "columns", ""): c += ["--ui-column", self.a.columns]
        if getattr(self.a, "windows", ""): c += ["--ui-window", self.a.windows]
        c += ["--ui-app=" + app, "--ui-label=" + self.label]
        return c

    def runs_for(self, env):
        return self.a.host_runs if self.envs[env].kind == "host" else self.a.runs

    def run_container(self, env, screen, extra=(), user=None):
        e = self.envs[env]; part = "%s-%s.raw" % (env, screen.replace(":", "_"))
        open(os.path.join(self.parts, part), "w").close()
        mounts = ["-v", "%s:/uitest:ro" % PKG, "-v", "%s:/gametests:ro" % GAME_TESTS, "-v", "%s:/out" % self.out, "-e", "PYTHONPATH=/uitest/src",
                  "-v", "%s:/app:ro" % os.path.dirname(self.path)]
        app = "/app/" + os.path.basename(self.path)
        # --init: the container's first process passes signals on, so stopping uitest stops the container (a shell as PID 1 ignored them)
        cname = re.sub(r"[^A-Za-z0-9_.-]", "_", "uitest-%d-%s-%s" % (os.getpid(), self.name, part[:-4]))   # Docker's name rules
        if e.kind == "stages": cmd = self.stages_command(e, cname, mounts, extra, self.pytest_args(env, screen, part, app, out="/tmp/out"))
        else: cmd = ["docker", "run", "--rm", "--init", "--name", cname] + mounts + list(extra) + [self.images[e.image]["tag"]] + give_back_output(self.name) + self.pytest_args(env, screen, part, app)
        limit = (self.a.cell_timeout or 0) * 60
        r, done = self.follow(cmd, part, timeout=limit, stop=lambda: subprocess.run(["docker", "kill", cname], capture_output=True, timeout=60))
        if r.returncode == TIMED_OUT:
            # a HARD line, so the report lists it; the runs finished before the timeout stay in the result set
            with open(os.path.join(self.parts, part), "a") as f:
                f.write("HARD wm=%s screen=%s build=%s reason=timed out after %g min (--cell-timeout); the container was stopped\n" % (env, screen, self.label, self.a.cell_timeout))
        self.collect(env, screen, part, r, done)

    def follow(self, cmd, part, poll=2.0, timeout=0, stop=None, **kw):
        """Run one pytest (container or host) and copy its raw part into the result set as its lines arrive, so <name>.raw grows during
        the run and a run that is stopped keeps what it measured. Stopping uitest stops the pytest too (SIGTERM, which `docker run`
        passes on to the container). After `timeout` s (0 = never) it calls stop() and terminates the pytest; the returncode is then
        TIMED_OUT. -> (CompletedProcess, bytes of the part already copied)."""
        path = os.path.join(self.parts, part); done = 0; t0 = time.monotonic(); late = False
        with tempfile.TemporaryFile("w+") as out, tempfile.TemporaryFile("w+") as err:
            p = subprocess.Popen(cmd, stdout=out, stderr=err, text=True, **kw)
            try:
                while p.poll() is None:
                    done = self.copy_part(path, done)
                    if timeout and time.monotonic() - t0 > timeout:
                        late = True; say("  TIMED OUT after %d s: stopping it, then on to the next cell" % timeout)
                        if stop:
                            try: stop()
                            except (OSError, subprocess.SubprocessError): pass
                        break
                    time.sleep(poll)
            finally:
                if p.poll() is None:
                    p.terminate()
                    try: p.wait(30)
                    except subprocess.TimeoutExpired: p.kill()
            done = self.copy_part(path, done); out.seek(0); err.seek(0)
            return subprocess.CompletedProcess(cmd, TIMED_OUT if late else p.returncode, out.read(), err.read()), done

    def copy_part(self, path, done):
        """Append the whole lines of the part file past byte `done` to the result set -> the new `done`."""
        try:
            with open(path, "rb") as f: f.seek(done); data = f.read()
        except OSError: return done
        data = data[:data.rfind(b"\n") + 1]
        if data:
            with open(self.raw, "ab") as f: f.write(data)
        return done + len(data)

    def collect(self, env, screen, part, r, done=0):
        """After one pytest run (container or host): its output's last line, the rest of its raw part into the result set (follow() copied
        the lines that came earlier), or a SKIP row if it never ran."""
        tail = [l for l in r.stdout.splitlines() if l.strip()][-1:] or [r.stderr.strip()[-200:]]
        say("  %s" % tail[0])
        # a failed pytest (hard failure) leaves a SKIP row with the reason
        data = open(os.path.join(self.parts, part)).read()
        rest = open(os.path.join(self.parts, part), "rb").read()[done:]
        if rest: open(self.raw, "ab").write(rest)
        # failing tests are measurements (pytest rc 1); hard failures are HARD lines in the raw file (report.py lists them) or an unusable pytest run
        if r.returncode not in (0, 1, 5) and "RESULT" not in data and "HARD" not in data:
            self.skip(env, screen, "hard failure: pytest rc=%d: %s" % (r.returncode, (r.stdout.strip().splitlines() or r.stderr.strip().splitlines() or [""])[-1][:160]))

    # ------------------------------------------------------------ the three groups
    def docker_cells(self, env_names, screens):
        for env in env_names:
            if env not in self.envs: say("unknown environment '%s' (see environments.toml)" % env); continue
            e = self.envs[env]
            for sc in screens:
                if e.kind in ("wayland", "stages") and not sc[0].isdigit(): sc = "3840x1080"
                if not self.docker_ok: self.skip(env, sc, "not available: " + self.docker_why); continue
                if e.kind == "stages":
                    why = self.stages_problem(e)
                    if why: self.skip(env, sc, "not available: " + why); continue
                elif not self.ensure_image(e.image): self.skip(env, sc, "not available: Docker image %s could not be built" % self.images[e.image]["tag"]); continue
                extra = device_args(e)   # a missing device is not passed; the render_device precondition test then fails inside
                if e.headed:
                    h, why = headed_args(); extra = list(h) + extra
                    if why: self.skip(env, sc, "not available: " + why); continue
                    say("WARNING: %s opens a KWin window on THIS desktop; do not touch the mouse or keyboard while it runs." % env)
                say("== %s %s (%s, %d runs) %s" % (env, sc, self.label, self.runs_for(env), time.strftime("%T")))
                self.run_container(env, sc, extra)

    def host(self):
        st = os.environ.get("XDG_SESSION_TYPE", "unknown"); h = envinfo.detect_host(self.envs)
        self.add("HOSTENV " + " ".join("%s=%s" % kv for kv in h.items()))
        say("== host: session=%s desktop=%s DISPLAY=%s WAYLAND_DISPLAY=%s" % (st, h["desktop"], os.environ.get("DISPLAY", "unset"), os.environ.get("WAYLAND_DISPLAY", "unset")))
        say("WARNING: host mode opens real Oolite windows on THIS desktop (about 20 s each), presses keys and moves the pointer.\n"
              "         Do not touch the mouse or keyboard during the automated runs.")
        if not self.a.no_prompt and sys.stdin.isatty():
            if input("Continue with host mode? [y/N] ").strip().lower()[:1] != "y": self.skip("host-" + h["desktop"].lower(), "host", "not run: declined at the confirmation"); return
        else: time.sleep(5)
        scr = envinfo.screen_size(); names = ["host-x11"] if st != "wayland" else ["host-xwayland", "host-native"]
        if not os.environ.get("DISPLAY") and not os.environ.get("WAYLAND_DISPLAY"):
            for n in names: self.skip(n, scr, "not available: no desktop session"); return
        for n in names:
            e = self.envs[n]
            if e.session == "Wayland native": self.host_cell(n, scr); continue
            if not os.environ.get("DISPLAY"): self.skip(n, scr, "not available: no DISPLAY (X11/XWayland) in this session"); continue
            helper = None
            if self.docker_ok and self.ensure_image(e.image): helper = self.start_helper(e)
            elif not all(shutil.which(t) for t in ("xwininfo", "xprop", "xdotool", "xrandr")):
                self.skip(n, scr, "not available: X tools missing on host and no helper container (%s)" % (self.docker_why or "image build failed")); continue
            say("== %s: game on the host, X measured %s (%d runs) %s" % (n, "in helper container " + helper if helper else "with host tools", self.a.host_runs, time.strftime("%T")))
            try: self.host_cell(n, scr, helper)
            finally:
                if helper: subprocess.run(["docker", "rm", "-f", helper], capture_output=True)

    def start_helper(self, e):
        """Helper container: python-xlib + X tools, sharing the host X display. Only measures; the game runs on the host."""
        name = "uitest-helper"; subprocess.run(["docker", "rm", "-f", name], capture_output=True)
        xa = os.environ.get("XAUTHORITY") or os.path.expanduser("~/.Xauthority")
        cmd = ["docker", "run", "-d", "--rm", "--name", name, "--net=host", "-e", "DISPLAY=" + os.environ["DISPLAY"], "-v", "/tmp/.X11-unix:/tmp/.X11-unix",
               "-v", "%s:/uitest:ro" % PKG, "-e", "PYTHONPATH=/uitest/src"]
        if os.path.exists(xa): cmd += ["-v", xa + ":/tmp/hostxauth:ro", "-e", "XAUTHORITY=/tmp/hostxauth"]
        cmd += [self.images[e.image]["tag"], "sleep", "infinity"]
        return name if subprocess.run(cmd, capture_output=True).returncode == 0 else None

    def host_cell(self, env, scr, helper=None):
        """One host environment: every pytest test, run here on the host with the venv's pytest; without the venv only the startup checks."""
        py, why = host_python(os.path.join(self.out, "host-venv.log"))
        if py is None:
            say("  NOTE: %s; only the startup checks run (frame, focus, centring)" % why)
            self.add("WARN wm=%s build=%s run=0 text=only the startup checks ran (frame, focus, centring): %s, so the screen, key, mouse and F12 tests did not" % (env, self.label, why))
            return self.host_inprocess(env, scr, helper)
        part = "%s-%s.raw" % (env, scr.replace(":", "_")); open(os.path.join(self.parts, part), "w").close()
        cmd = self.pytest_args(env, scr, part, self.path, python=py, tests=GAME_TESTS, reg=self.a.registry or registry.DEFAULT_PATH, out=self.out)
        cmd += ["--ui-helper", helper] if helper else []
        cmd += ["--ui-no-prompt"] if self.a.no_prompt else []
        # output captured as for the containers; the ask probe's questions still reach the user, it talks to /dev/tty directly
        self.collect(env, scr, part, *self.follow(cmd, part, env=dict(os.environ, PYTHONPATH=os.path.join(PKG, "src"), PYTHONDONTWRITEBYTECODE="1")))

    def host_inprocess(self, env, scr, helper=None):
        """Runs ON THE HOST (host libraries and drivers), pure stdlib. X rows: measured through the helper container; native Wayland:
        KWin D-Bus / sway IPC probes, else y/n questions. Under XWayland on KDE the KWin probe cross-checks frame/focus."""
        e = self.envs[env]
        s = Session(e, scr, probe_kw={"no_prompt": self.a.no_prompt}, helper=helper)
        try: s.start()
        except SessionError as ex: self.skip(env, scr, "not available: %s" % ex); return
        opts = scenarios.Opts(tol=self.a.tol)
        try:
            say("== %s %s (%d runs) %s" % (self.label, env, self.a.host_runs, time.strftime("%T")))
            for n in range(1, self.a.host_runs + 1):
                g = scenarios.Game(self.path, [], s.game_env).start()
                try:
                    if not self.a.no_prompt: say(">> Run %d: the Oolite window is open now. Please look at it (do not close it)." % n)
                    rec = scenarios.record(s, g, env, self.label, scr, n, opts)
                finally: g.stop()
                self.add(raw_results.format_result(rec))
        finally: s.stop()

    def report(self):
        """The single-build report of this result set (no verdicts against another build)."""
        hdr = self.stem + "-env.txt"; open(hdr, "w").write(envinfo.header(self.version()) + "\npurpose: %s\n" % (self.purpose or "not given") +
                                                          "build %s: %s\n" % (self.label, os.path.basename(self.path))); md = self.md
        argv = [self.raw, md, "--control", self.label, "--minruns", str(self.a.minruns), "--host-minruns", str(self.a.host_runs), "--tol", str(self.a.tol), "--header", hdr]
        if getattr(self.a, "all_columns", False): argv.append("--all-columns")
        if self.role: argv += ["--role", self.role[0], "--comparison", self.role[1], "--against", self.role[2]]
        rc = report.main(argv)
        say("Report: %s\n(raw: %s, environment: %s; send these files)" % (md, self.raw, hdr)); return rc

    def version(self):
        try: return subprocess.run(["git", "describe", "--always", "--dirty"], cwd=PKG, capture_output=True, text=True).stdout.strip() or "unversioned"
        except OSError: return "unversioned"


def build_parser():
    p = argparse.ArgumentParser(prog="uitest.py", description="Window frame / focus / centring tests for Oolite builds. `uitest run LABEL:APPIMAGE` tests one build; "
                                "`uitest compare --control SET --candidate SET` compares saved result sets; with several builds the FIRST label is the control.")
    p.add_argument("builds", nargs="*", help="label:path/to/Oolite.AppImage (`uitest run` takes exactly one)")
    p.add_argument("--env", "--wm", dest="env", default=DEFAULT_ENVS, help="environment names from environments.toml (default: the X11 window managers)")
    p.add_argument("--screens", default="3840x1080", help="WxH or 2head, comma separated")
    p.add_argument("--runs", type=int, default=10); p.add_argument("--toggle", action="store_true")
    p.add_argument("--wayland", action="store_true", help="also the headless Wayland compositors (XWayland and native)")
    p.add_argument("--host", action="store_true", help="also the live desktop (opens windows on your screen)")
    p.add_argument("--host-runs", type=int, default=5); p.add_argument("--no-prompt", action="store_true")
    p.add_argument("--out"); p.add_argument("--name"); p.add_argument("--control"); p.add_argument("--candidates", default="")
    p.add_argument("--tests", default="", help="run only these tests, comma separated, with or without the test_ prefix (e.g. has_frame,gets_focus); see the tests folder next to the framework")
    p.add_argument("--quick", action="store_true", help="smoke run: 1 run, first screen size only, and (unless --tests is given) only %s" % QUICK_TESTS)
    p.add_argument("--columns", default="", help="run only the tests in these desktop-matrix columns, comma separated (e.g. F12,TITLE_BAR; `uitest tests` lists them)")
    p.add_argument("--windows", default="", help="run only the tests that declare one of these windows, comma separated (splash, main)")
    p.add_argument("--all-columns", action="store_true", help="report: show every desktop-matrix column, 'not run' where nothing ran (to see the gaps)")
    p.add_argument("--minruns", type=int, default=10); p.add_argument("--tol", type=int, default=40); p.add_argument("--equiv", default="")
    p.add_argument("--cell-timeout", type=float, default=0, metavar="MIN", help="stop a Docker environment x screen that runs longer than this and go on to the next (0 = no limit)")
    p.add_argument("--registry", default=""); p.add_argument("--list", action="store_true", help="list the registry and exit")
    p.add_argument("--report", metavar="PATH", help="markdown report path (raw and env files take the same stem); default results/uitest-<date>-<label>.md")
    p.add_argument("--desc", default="", help="REQUIRED (or --desc-file): what this run is for (shown as Purpose at the top of the report)")
    p.add_argument("--desc-file", metavar="PATH", help="same, from a (markdown) file")
    p.add_argument("--note", action="append", default=[], metavar="LABEL=TEXT", help="note for a build, shown in the Builds table (repeatable)")
    p.add_argument("--source", action="append", default=[], metavar="LABEL=TEXT",
                   help="where a build's AppImage came from (a release, a CI run, a URL), shown in the report's Evidence (repeatable); "
                        "default: what `uitest fetch` recorded next to it, else the local file")
    p.add_argument("-q", "--quiet", action="store_true", help="print only PASS or FAIL (errors on stderr); the report files are still written")
    p.add_argument("--strict", action="store_true", help="SUSPECT and STILL BROKEN also count as FAIL")
    p.add_argument("--selftest", action="store_true", help="run the verdict self-test and exit")
    p.add_argument("--report-only", metavar="RAW", help="render a report from an existing raw file and exit")
    return p


def host_python(log, venv=None, run=subprocess.run):
    """(python of the host-mode venv, '') or (None, why). Made on first use with `python3 -m venv` and HOST_PYTEST from PyPI (log: `log`);
    pytest is never installed into the host's own python."""
    venv = venv or HOST_VENV; py = os.path.join(venv, "bin", "python")
    want = HOST_PYTEST.split("==")[1]
    def has_pytest():
        return os.path.exists(py) and run([py, "-c", "import pytest; print(pytest.__version__)"], capture_output=True, text=True).stdout.strip() == want
    if has_pytest(): return py, ""
    say("Making the host-mode venv %s with %s (first use only). Log: %s" % (venv, HOST_PYTEST, log))
    with open(log, "w") as lf:
        for c in ([sys.executable, "-m", "venv", venv], [py, "-m", "pip", "install", "-q", HOST_PYTEST]):
            if run(c, stdout=lf, stderr=subprocess.STDOUT).returncode != 0:
                return None, "could not make the host-mode venv (%s failed; see %s)" % (" ".join(c[:4]), log)
    return (py, "") if has_pytest() else (None, "the host-mode venv has no %s (see %s)" % (HOST_PYTEST, log))


def device_args(e, exists=os.path.exists):
    """docker run options for the host devices an environment declares (`devices`), the ones the host has."""
    return [a for d in e.devices if exists(d) for a in ("--device", d)]


def image_hash(dockerfile, root=PKG, with_docker_dir=True):
    """sha256 (16 hex) of an image's Dockerfile and every file in docker/ (what its COPY lines can take): the label that tells a stale
    image from a current one.
    with_docker_dir=False: the Dockerfile alone (the stages' images copy nothing from docker/)."""
    h = hashlib.sha256()
    extra = {os.path.join(d, f) for d, _, fs in os.walk(os.path.join(root, "docker")) for f in fs} if with_docker_dir else set()
    files = sorted({os.path.join(root, dockerfile)} | extra)
    for f in files:
        h.update(os.path.relpath(f, root).encode() + b"\0")
        with open(f, "rb") as fh: h.update(fh.read() + b"\0")
    return h.hexdigest()[:16]


def headed_args(environ=None, exists=os.path.exists, hostname=socket.gethostname):
    """docker run options for a headed environment: the host X socket (only that one, so the compositor's XWayland display stays
    inside the container), the X cookie (matched by hostname), the GPU (a nested kwin_wayland needs a render node). -> (args, why-not)."""
    environ = os.environ if environ is None else environ
    m = re.fullmatch(r"(?:unix)?:(\d+)(?:\.\d+)?", environ.get("DISPLAY", ""))
    if not m: return (), "headed needs a local host X display (DISPLAY is %r)" % environ.get("DISPLAY", "")
    sock = "/tmp/.X11-unix/X" + m[1]
    if not exists(sock): return (), "headed: no X socket %s" % sock
    if not exists("/dev/dri"): return (), "headed needs /dev/dri (GPU) on the host"
    args = ["--device", "/dev/dri", "--hostname", hostname(), "-v", "%s:%s" % (sock, sock), "-e", "UITEST_HOST_DISPLAY=:" + m[1]]
    xa = environ.get("XAUTHORITY") or os.path.expanduser("~/.Xauthority")
    if exists(xa): args += ["-v", xa + ":/tmp/hostxauth:ro", "-e", "UITEST_HOST_XAUTHORITY=/tmp/hostxauth"]
    return args, ""


def failed_tests(raw):
    """['test (env)'] for every TEST line of the raw file that failed. The verdict counts only the RESULT criteria, so a single-build run needs this."""
    out = []
    try: lines = open(raw).read().splitlines()
    except OSError: return out
    for ln in lines:
        m = re.match(r"TEST wm=(\S+) .*? test=(\S+) (?:(?!outcome=)\S+=\S* )*outcome=failed", ln)   # column= window= (#109) may come between
        if m: out.append("%s (%s)" % (m[2], m[1]))
    return out


def compare_parser():
    p = argparse.ArgumentParser(prog="uitest.py compare", description="Verdicts (FIXED / REGRESSED / ...) from result sets written by separate `uitest run`s.")
    p.add_argument("--control", required=True, metavar="SET", help="the control's result set: results/<name> or results/<name>.raw")
    p.add_argument("--candidate", action="append", required=True, metavar="SET", help="a candidate's result set (repeatable)")
    p.add_argument("--report", metavar="PATH", help="markdown report path; default results/compare-<date>-<candidates>.md")
    p.add_argument("--desc", default="", help="what this comparison is for (default: the control run's purpose)")
    p.add_argument("--minruns", type=int, default=10); p.add_argument("--host-minruns", type=int, default=5); p.add_argument("--tol", type=int, default=40)
    p.add_argument("--equiv", default=""); p.add_argument("--registry", default="")
    p.add_argument("-q", "--quiet", action="store_true"); p.add_argument("--strict", action="store_true")
    return p


def read_set(path):
    """A result set -> (raw path, label, lines). Accepts results/<name>, results/<name>.raw or results/<name>.md."""
    stem = re.sub(r"\.(raw|md)$", "", path); raw = stem + ".raw"
    try: lines = open(raw).read().splitlines()
    except OSError: _die("result set not found: %s" % raw)
    labels = []
    for ln in lines:
        if ln.startswith("SET "): labels.append(json.loads(ln[4:])["label"])
    if not labels:   # older raw files have no SET header: the builds of their BUILD lines
        labels = [json.loads(ln[6:])["label"] for ln in lines if ln.startswith("BUILD ")]
    if len(set(labels)) != 1: _die("%s is not a single-build result set (builds: %s); make one per build with `uitest run`" % (raw, ", ".join(labels) or "none"))
    return raw, labels[0], lines


SAME_IN_A_MERGE = ("label", "sha256", "runs", "screens", "toggle", "tests")   # what makes two sets' counts mean the same thing


def merge_sets(sets, stem):
    """One build's result sets from separate runs (CI: one job per Docker image, #108) -> <stem>.raw, one set over all their
    environments, which `uitest compare` and --report-only read like any other. The sets must be of the same build, run the same way,
    on different environments. -> the merged raw path."""
    read = [read_set(x) for x in sets]
    heads = []
    for raw, _, lines in read:
        h = next((json.loads(ln[4:]) for ln in lines if ln.startswith("SET ")), None)
        if h is None: _die("%s has no SET line (made before result sets had one): rerun it to merge it" % raw)
        heads.append(h)
    for k in SAME_IN_A_MERGE:
        vals = {json.dumps(h.get(k)) for h in heads}
        if len(vals) > 1: _die("the sets differ in %s (%s): merge only one build's sets, run the same way" % (k, ", ".join(sorted(vals))))
    envs = [e for h in heads for e in h["envs"]]
    twice = sorted({e for e in envs if envs.count(e) > 1})
    if twice: _die("%s is in more than one set: its runs would be counted twice" % ", ".join(twice))
    head = dict(heads[0], name=os.path.basename(stem), envs=envs, merged=[raw for raw, _, _ in read])
    out = ["SET " + json.dumps(head)]
    out += [ln for ln in read[0][2] if ln.startswith(("PURPOSE ", "BUILD "))]
    for _, _, lines in read: out += [ln for ln in lines if not ln.startswith(("SET ", "PURPOSE ", "BUILD "))]
    os.makedirs(os.path.dirname(stem) or ".", exist_ok=True)
    open(stem + ".raw", "w").write("\n".join(out) + "\n")
    with open(stem + "-env.txt", "w") as f:
        for raw, _, _ in read:
            env = raw[:-4] + "-env.txt"
            f.write("== %s\n" % raw + (open(env).read() if os.path.exists(env) else "(no environment file)\n") + "\n")
    return stem + ".raw"


def merge_main(argv):
    p = argparse.ArgumentParser(prog="uitest merge", description="Join one build's result sets from separate runs into one set (#108).")
    p.add_argument("out", help="the merged set: results/<name> (writes <name>.raw and <name>-env.txt)")
    p.add_argument("sets", nargs="+", help="result sets of the same build: results/<name> or results/<name>.raw")
    a = p.parse_args(argv)
    raw = merge_sets(a.sets, re.sub(r"\.raw$", "", a.out))
    say("merged %d set%s into %s" % (len(a.sets), "" if len(a.sets) == 1 else "s", raw))
    return 0


def compare_sets(control, candidates, stem, desc=""):
    """Join the result sets into <stem>.raw (one PURPOSE line, every set's other lines) -> (raw path, control label, candidate labels)."""
    sets = [read_set(control)] + [read_set(c) for c in candidates]
    labels = [l for _, l, _ in sets]
    if len(set(labels)) != len(labels): _die("two result sets have the same build label (%s): rename one with uitest run's label" % ", ".join(labels))
    purpose = desc
    if not purpose:
        for ln in sets[0][2]:
            if ln.startswith("PURPOSE "): purpose = json.loads(ln[8:])
    out = ["PURPOSE " + json.dumps(purpose)]
    for raw, _, lines in sets:
        out += ["SOURCE " + json.dumps({"set": raw})] + [ln for ln in lines if not ln.startswith("PURPOSE ")]
    os.makedirs(os.path.dirname(stem) or ".", exist_ok=True)
    open(stem + ".raw", "w").write("\n".join(out) + "\n")
    hdr = stem + "-env.txt"
    with open(hdr, "w") as f:
        for raw, label, _ in sets:
            env = raw[:-4] + "-env.txt"
            f.write("== %s (%s)\n" % (label, raw) + (open(env).read() if os.path.exists(env) else "(no environment file)\n") + "\n")
    return stem + ".raw", labels[0], labels[1:]


def exit_code(L, md, quiet=False, strict=False, failed=None):
    """EXIT_* from report.LAST; `failed` (single-build runs) = failed tests, which fail the run even without a verdict."""
    if not L.get("measured"):
        print("uitest: error: nothing was measured (see %s)" % md, file=sys.stderr); return EXIT_ERROR
    if L.get("not_tested"):   # an environment that never ran is not a pass (#105)
        if not quiet: print("NOT TESTED: " + "; ".join(L["not_tested"]))
        return EXIT_FAIL
    if failed and not quiet: print("FAILED TESTS: " + "; ".join(failed))   # named even when a failed run already fails the set (#124)
    if L["regressed"] or (strict and (L["suspect"] or L["still_broken"])) or failed: return EXIT_FAIL
    return EXIT_PASS


def unproven(L):
    """'' or why a comparison with nothing REGRESSED is still no pass: SUSPECT cells, where a candidate failed and the control passed but
    there were too few runs to be sure. A plain PASS there would read as "no regression" (#124). Cells that merely need more runs (nothing
    failed) are counted on the FINAL line, not here: with a few runs every cell is one."""
    return "%d SUSPECT: the candidate failed where the control passed; rerun with more runs (--runs); --strict fails on SUSPECT" % L["suspect"] if L.get("suspect") else ""


def finish(rc, md, quiet, unsure=""):
    """Print the last line: PASS / FAIL / ERROR, or NOT PROVEN when nothing failed but the runs cannot show there is no regression
    (`unsure`, from unproven()). The exit code is unchanged: NOT PROVEN exits 0, as PASS does, unless --strict."""
    word = "NOT PROVEN" if rc == EXIT_PASS and unsure else None
    if quiet and rc != EXIT_ERROR: print(word or ("PASS" if rc == EXIT_PASS else "FAIL"))
    elif not quiet: print((word + " (%s)" % unsure if word else {EXIT_PASS: "PASS (only what 'What a pass covers' lists)", EXIT_FAIL: "FAIL",
                                                                 EXIT_ERROR: "ERROR (could not run)"}[rc]) + "  report: " + md)   # #68
    return rc


def compare_main(argv):
    a = compare_parser().parse_args(argv)
    envs = registry.load(a.registry or None)[0]; report.set_registry(envs)
    out, name = output_stem(argparse.Namespace(report=a.report, out=None, name=None), "compare-%s-%s" % (stamp(), "+".join(read_set(c)[1] for c in a.candidate)))
    stem = os.path.join(out, name)
    raw, control, cands = compare_sets(a.control, a.candidate, stem, a.desc)
    md = stem + ".md"
    with contextlib.redirect_stdout(io.StringIO()) if a.quiet else contextlib.nullcontext():
        report.main([raw, md, "--control", control, "--candidates", ",".join(cands), "--minruns", str(a.minruns), "--host-minruns", str(a.host_minruns),
                     "--tol", str(a.tol), "--equiv", a.equiv, "--header", stem + "-env.txt", "--registry", a.registry or registry.DEFAULT_PATH])
    return finish(exit_code(report.LAST, md, a.quiet, a.strict), md, a.quiet, unproven(report.LAST))


def only_label(raw):
    """The build label of a raw file that holds one build, else None. `--report-only` takes it as the control when none is given:
    with the old default, `base`, a set labelled anything else counted no runs and said "Result: 0 passed" (#69)."""
    labels = set()
    try:
        with open(raw) as f:
            for ln in f:
                if ln.startswith(("RESULT ", "TEST ")):
                    m = re.search(r"\bbuild=(\S+)", ln)
                    if m: labels.add(m.group(1))
    except OSError: return None
    return labels.pop() if len(labels) == 1 else None


def run_one(a, build, name=None, note="", role=None):
    """The coordinator for one build -> (Runner, rc). rc is None when the run itself is fine (the caller decides from the report).
    role: (side, comparison name, control label) when the build is one side of a comparison, for its report's first line (#112)."""
    r = Runner(a, build, name, note, role)
    names = [x for x in a.env.split(",") if x] + ([x for x in WAYLAND_ENVS.split(",")] if a.wayland else [])
    r.docker_cells(names, a.screens.split(","))
    if a.host: r.host()
    r.report()
    want_docker = any(n in r.envs and r.envs[n].kind != "host" for n in names)
    if want_docker and not r.docker_ok:
        print("uitest: error: %s (docker environments were requested)" % r.docker_why, file=sys.stderr); return r, EXIT_ERROR
    return r, None


def list_tests(argv, run=subprocess.run):
    """`uitest tests [pytest args]`: each game test with its matrix column, windows and smoke flag, and where each was set (function,
    class, module, folder or default), by collecting tests/ui with the plugin's --ui-list. Needs pytest in this python; runs no test."""
    cmd = [sys.executable, "-m", "pytest", "-qq", "--collect-only", "-p", "no:cacheprovider", "-c", os.path.join(GAME_TESTS, "pytest.ini"),
           GAME_TESTS, "--rootdir", GAME_TESTS, "--ui-list"] + list(argv)
    env = dict(os.environ, PYTHONPATH=os.path.join(PKG, "src") + os.pathsep + os.environ.get("PYTHONPATH", ""))
    try: return run(cmd, env=env).returncode
    except OSError as e: print("uitest tests: cannot run pytest: %s" % e, file=sys.stderr); return EXIT_ERROR


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["stages"]:
        from . import stages
        try: return stages.main(argv[1:])
        except SystemExit as e: return e.code if isinstance(e.code, int) else EXIT_ERROR
    if argv[:1] == ["coverage"]:
        try: return report.coverage_main(argv[1:])
        except SystemExit as e: return e.code if isinstance(e.code, int) else EXIT_ERROR
    if argv[:1] == ["compare"]:
        try: return compare_main(argv[1:])
        except SystemExit as e: return e.code if isinstance(e.code, int) else EXIT_ERROR
    if argv[:1] == ["tests"]: return list_tests(argv[1:])
    if argv[:1] == ["merge"]:
        try: return merge_main(argv[1:])
        except SystemExit as e: return e.code if isinstance(e.code, int) else EXIT_ERROR
    if argv[:1] == ["fetch"]:
        from . import fetch
        try: return fetch.main(argv[1:])
        except SystemExit as e: return e.code if isinstance(e.code, int) else EXIT_ERROR
    if argv[:1] == ["ci-plan"]:
        from . import ci
        try: return ci.main(argv[1:])
        except SystemExit as e: return e.code if isinstance(e.code, int) else EXIT_ERROR
    single = argv[:1] == ["run"]
    a = build_parser().parse_args(argv[1:] if single else argv)
    if a.quick:
        a.runs, a.host_runs, a.minruns = 1, 1, 1
        a.screens = a.screens.split(",")[0]
        a.tests = a.tests or QUICK_TESTS
    if a.tests and unknown_tests(a.tests):
        print("uitest: --tests names no test called %s. Tests in %s: %s" % (", ".join(unknown_tests(a.tests)), GAME_TESTS,
              ", ".join(sorted(n[5:] for n in known_tests()))), file=sys.stderr)
        return EXIT_ERROR
    if a.selftest: return report.main(["--selftest"])
    if a.report_only:
        return report.main([a.report_only, a.report or a.report_only[:-4] + ".md" if a.report_only.endswith(".raw") else a.report or "report.md",
                            "--control", a.control or only_label(a.report_only) or "base", "--candidates", a.candidates, "--minruns", str(a.minruns),
                            "--host-minruns", str(a.host_runs), "--tol", str(a.tol), "--registry", a.registry or registry.DEFAULT_PATH]
                           + (["--all-columns"] if a.all_columns else []))
    if a.list:
        from . import stages
        envs, _ = registry.load(a.registry or None)
        for n, e in envs.items(): say("%-20s %-8s %-15s %-8s image=%s" % (n, e.family, e.session, e.kind, e.image or stages.image_tag(e.cell[0], e.variant)))
        return 0
    if not a.builds: build_parser().print_usage(file=sys.stderr); return EXIT_ERROR
    if single and len(a.builds) != 1: print("uitest: error: `uitest run` takes exactly one LABEL:APPIMAGE (compare runs with `uitest compare`)", file=sys.stderr); return EXIT_ERROR
    if not (a.desc.strip() or a.desc_file):
        print("uitest: error: --desc TEXT (or --desc-file PATH) is required: say what this run is for, it heads the report", file=sys.stderr)
        return EXIT_ERROR
    global _QUIET
    _QUIET = a.quiet
    sink = io.StringIO() if a.quiet else None
    try:
        with contextlib.redirect_stdout(sink) if a.quiet else contextlib.nullcontext():
            builds = [parse_build(b) for b in a.builds]
            if len({l for l, _ in builds}) != len(builds): _die("two builds have the same label")
            notes = parse_notes(a, [l for l, _ in builds]); parse_notes(a, [l for l, _ in builds], "--source")   # stop on a bad --source before any run
            if len(builds) == 1:
                r, rc = run_one(a, builds[0], note=notes.get(builds[0][0], ""))
                if rc is None: rc = exit_code(report.LAST, r.md, a.quiet, a.strict, failed_tests(r.raw))
                md = r.md
            else:   # several builds: one `run` per build (results/<name>-<label>), then `compare` into results/<name>
                control = a.control or builds[0][0]
                if control not in [l for l, _ in builds]: _die("--control '%s' is not one of the labels" % control)
                out, name = output_stem(a, "uitest-%s-%s" % (stamp(), "+".join(l for l, _ in builds if l != control)))
                sets = {}; rc = None
                for b in builds:
                    side = "control" if b[0] == control else "candidate"
                    r, brc = run_one(a, b, "%s-%s" % (name, b[0]), notes.get(b[0], ""), (side, name, control))
                    sets[b[0]] = r.stem; rc = brc if brc is not None else rc
                cands = [c for c in (a.candidates.split(",") if a.candidates else [l for l, _ in builds if l != control]) if c]
                md = os.path.join(out, name + ".md")
                if rc is None:
                    raw, _, _ = compare_sets(sets[control], [sets[c] for c in cands], os.path.join(out, name), purpose_of(a))
                    report.main([raw, md, "--control", control, "--candidates", ",".join(cands), "--minruns", str(a.minruns), "--host-minruns", str(a.host_runs),
                                 "--tol", str(a.tol), "--equiv", a.equiv, "--header", os.path.join(out, name + "-env.txt")])
                    say("Report: %s (per-build result sets: %s)" % (md, ", ".join(sets[l] + ".raw" for l, _ in builds)))
                    rc = exit_code(report.LAST, md, a.quiet, a.strict)
    except SystemExit as e:
        return e.code if isinstance(e.code, int) else EXIT_ERROR
    finally:
        _QUIET = False
    return finish(rc, md, a.quiet, unproven(report.LAST))   # single-build runs have no candidate cells, so never NOT PROVEN
