"""Environment registry: environments.toml -> Environment objects. One [families.<name>] table per window manager / compositor
(its display name, how host mode recognises it, its version command), one [env.<name>] table per way of running it."""
import os
import re
import tomllib
from dataclasses import dataclass, field

from . import probes

DEFAULT_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "environments.toml")
SESSIONS = ("X11", "XWayland", "Wayland native", "live desktop")
KINDS = ("x11", "wayland", "host", "stages")
PROBES = probes.names()                       # one per module in probes/ (#111), plus "none"
WINDOW_PROBES = probes.window_state_names()   # probes that see the window's size and full-screen state, which F12 is judged by


class RegistryError(ValueError):
    pass


@dataclass(frozen=True)
class Family:
    """A window manager or compositor, whichever session it runs in: what the report calls it, and how to find it on a live desktop."""
    key: str                       # the [families.<key>] name; an environment's family = <key>
    name: str                      # what the report shows, e.g. "KWin"
    detect: tuple = ()             # host mode: names that, found in the X window manager's name or XDG_CURRENT_DESKTOP, identify it
    version_cmd: str = ""          # the command whose output holds the version; every environment of the family inherits it
    version_re: str = r"[0-9][0-9.]+"


FAMILY_KEYS = {"name", "detect", "version_cmd", "version_re"}


@dataclass
class Environment:
    name: str
    family: str
    session: str
    image: str
    kind: str
    start: list = field(default_factory=list)
    probes: list = field(default_factory=lambda: ["x11"])
    version_cmd: str = ""
    version_re: str = r"[0-9][0-9.]+"
    settle: float = 4.0            # trial.sh: sleep 4 after starting the WM
    settle_after: float = 3.0      # trial.sh: sleep 3 after the WM check succeeds
    ready_timeout: int = 20        # trial.sh: up to 20 polls, 1 s apart
    ready_socket: str = "wl0"
    files: dict = field(default_factory=dict)
    env: dict = field(default_factory=dict)
    post_start: list = field(default_factory=list)
    keys: str = "xtest"            # how keys and the mouse are injected: xtest (xdotool) | fakeinput (KWin fake-input, for headless kwin) | virtual (virtual keyboard + pointer, sway native) | shell (GNOME Shell's Eval, the GNOME stages) | vnc (a client of weston's VNC backend, headless weston, #53)
    keys_na: bool = False          # injected (XTEST) keys never reach X clients, e.g. headless kwin-xwayland
    tiling: bool = False           # a tiling compositor (sway): it sizes and places every window itself, so saved sizes and centring do not apply
    random_placement: bool = False # the compositor places new windows at random (weston's desktop-shell), so the centring tests do not apply
    devices: list = field(default_factory=list)   # host devices passed into the container, e.g. /dev/udmabuf (KWin's render device, no GPU)
    headed: bool = False           # the compositor runs as a window on the host X display (GPU passed in); $UITEST_HOST_DISPLAY names it
    where: str = "docker"
    distro: str = ""               # the host distribution, when an image exists to test one (Fedora, Ubuntu): shown in report rows (#74)
    cell: list = field(default_factory=list)   # kind stages: [distro folder, desktop, session] in stages/, e.g. ["ubuntu-26.04", "gnome", "wayland"]
    game: str = ""                 # kind stages: native (SDL picks the video driver) | x11 (SDL_VIDEODRIVER=x11)
    variant: str = ""              # kind stages: a variant of the distro's image, its Dockerfile's VARIANT build argument, e.g. noplugins (#98)
    os_name: str = field(default="", init=False)   # set by parse(): distro if given, else the image's os ("Debian 12"); the desktop matrix's OS column
    family_info: Family = field(default=None, init=False, repr=False)   # set by parse(): the [families.<family>] table

    @property
    def probe_specs(self):
        """[(probe name, fields or None)] from "name[:field,field]"."""
        out = []
        for p in self.probes:
            n, _, f = p.partition(":")
            out.append((n, tuple(f.split(",")) if f else None))
        return out

    @property
    def sees_window_state(self):
        """A probe here reports the window's size and full-screen state, which the F12 tests are judged by."""
        return any(n in WINDOW_PROBES for n, _ in self.probe_specs)

    @property
    def stage_cell(self):
        """(distro, desktop, session) as the stages/ folders name them, so stage scripts (observe.sh) resolve here too: a stages
        environment's cell, else (image, family, x11 | wayland). None on the live desktop (kind host), which has no stage scripts."""
        if self.cell: return tuple(self.cell)
        if self.kind == "host": return None
        return (self.image, self.family, "x11" if self.session == "X11" else "wayland")

    @property
    def game_mode(self):
        """How the game runs, as launch-linux's --game names it (the stage scripts' GAME_MODE): native | x11."""
        return self.game or ("native" if self.session == "Wayland native" else "x11")

    @property
    def mouse_na(self):
        """No way to inject mouse events: the mouse goes the same way as the keys (XTEST, or KWin fake-input)."""
        return self.keys_na


def parse_families(data):
    """[families.*] tables -> {key: Family}."""
    out = {}
    for key, f in data.get("families", {}).items():
        extra = set(f) - FAMILY_KEYS
        if extra: raise RegistryError("families.%s: unknown key(s) %s (a family takes %s)" % (key, ", ".join(sorted(extra)), ", ".join(sorted(FAMILY_KEYS))))
        if not isinstance(f.get("name"), str) or not f["name"]:
            raise RegistryError("families.%s: missing 'name', what the report calls it, e.g. name = \"KWin\"" % key)
        detect = f.get("detect", [])
        if not (isinstance(detect, list) and all(isinstance(d, str) and d for d in detect)):
            raise RegistryError("families.%s: detect must be a list of names, e.g. detect = [\"kwin\", \"kde\"]" % key)
        out[key] = Family(key=key, name=f["name"], detect=tuple(d.lower() for d in detect), version_cmd=f.get("version_cmd", ""),
                          version_re=f.get("version_re", Family.version_re))
    return out


def families(envs):
    """{key: Family} of these environments, in the order they first appear (host mode tries the families in that order)."""
    return {e.family_info.key: e.family_info for e in envs.values() if e.family_info}


def parse(data):
    """dict from tomllib -> ({name: Environment}, {image name: {dockerfile, tag}}). Validates every entry."""
    fams = parse_families(data)
    images = data.get("images", {})
    for iname, img in images.items():
        if not isinstance(img.get("os"), str) or not img.get("os"):
            raise RegistryError("images.%s: missing 'os', the distribution the image is built FROM, e.g. os = \"Debian 12\" (the desktop matrix's OS column)" % iname)
    envs = {}
    for name, e in data.get("env", {}).items():
        for req in ("family", "session", "kind") + (() if e.get("kind") == "stages" else ("image",)):
            if req not in e: raise RegistryError("env.%s: missing '%s'" % (name, req))
        if e["session"] not in SESSIONS: raise RegistryError("env.%s: session must be one of %s" % (name, ", ".join(SESSIONS)))
        if e["kind"] not in KINDS: raise RegistryError("env.%s: kind must be one of %s" % (name, ", ".join(KINDS)))
        if e["kind"] == "stages":
            if "image" in e or "start" in e:
                raise RegistryError("env.%s: kind stages takes no image or start: the image is stages/distros/<distro>/Dockerfile and `stage.sh start` starts the desktop" % name)
            c = e.get("cell")
            if not (isinstance(c, list) and len(c) == 3 and all(isinstance(x, str) and x for x in c)):
                raise RegistryError("env.%s: kind stages needs cell = [distro, desktop, session], e.g. [\"ubuntu-26.04\", \"gnome\", \"wayland\"]" % name)
            if e.get("game") not in ("native", "x11"): raise RegistryError("env.%s: kind stages needs game = \"native\" or \"x11\"" % name)
            if not re.fullmatch(r"[a-z0-9]*", e.get("variant", "")):
                raise RegistryError("env.%s: variant must be lower-case letters and digits (it becomes part of the image tag), e.g. \"noplugins\"" % name)
            e = dict(e, image="")
        elif "variant" in e: raise RegistryError("env.%s: variant is for kind stages only (a variant of a stages distro image)" % name)
        elif e["image"] not in images: raise RegistryError("env.%s: unknown image '%s'" % (name, e["image"]))
        if e["kind"] not in ("host", "stages") and not e.get("start"): raise RegistryError("env.%s: needs a start command" % name)
        if e["family"] not in fams:
            raise RegistryError("env.%s: family '%s' has no [families.%s] table: add one with its name in the report, e.g.\n"
                                "  [families.%s]\n  name = \"%s\"\n  detect = [\"%s\"]   # host mode\n  version_cmd = \"%s --version\""
                                % (name, e["family"], e["family"], e["family"], e["family"].capitalize(), e["family"], e["family"]))
        fam = fams[e["family"]]
        e = dict({k: getattr(fam, k) for k in ("version_cmd", "version_re") if k not in e}, **e)   # the environment's own wins
        known = {n for n, f in Environment.__dataclass_fields__.items() if f.init}
        extra = set(e) - known
        if extra: raise RegistryError("env.%s: unknown key(s) %s" % (name, ", ".join(sorted(extra))))
        env = Environment(name=name, **e)
        env.os_name = env.distro or images.get(env.image, {}).get("os", ""); env.family_info = fam
        for n, _ in env.probe_specs:
            if n not in PROBES: raise RegistryError("env.%s: unknown probe '%s'" % (name, n))
        envs[name] = env
    unused = [k for k in fams if k not in {e.family for e in envs.values()}]
    if unused: raise RegistryError("families.%s: no environment has family = \"%s\" (the report and host mode see a family through its environments)" % (unused[0], unused[0]))
    return envs, images


def load(path=None):
    with open(path or DEFAULT_PATH, "rb") as f:
        return parse(tomllib.load(f))


def display_info(envs):
    """{name: {family, session, where}} for the report (report.py)."""
    return {n: {"family": e.family, "session": e.session, "where": e.where, "distro": e.distro, "os": e.os_name} for n, e in envs.items()}
