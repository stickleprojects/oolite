"""The probe plugins (probes/, #111): each module declares a valid PLUGIN, the framework finds them by itself, no shared module
chooses by a compositor's name, and `python -m oolite_ui_test_framework.probes observe` prints observe.sh's format. Also the rest of
"adding a desktop edits no shared code" (#121): no shared module names a family from environments.toml, and every key injector a
plugin names is built from its own folder in docker/injectors/, which Dockerfile.wayland does not name."""
import ast
import os

import pytest

from oolite_ui_test_framework import fakeinput, probes, registry
from oolite_ui_test_framework.probes import __main__ as observe_cmd
from oolite_ui_test_framework.probes.common import NullProbe, Obs, Plugin, Probe
from oolite_ui_test_framework.probes.gnome import parse_observe

PKG = os.path.dirname(os.path.dirname(probes.__file__))
ROOT = os.path.dirname(os.path.dirname(PKG))   # tools/oolite-ui-test-framework
SHARED = ("registry.py", "session.py", "fakeinput.py", "scenarios.py", "preconditions.py", "xtool.py", "hostrun.py",
          "matrix.py", "envinfo.py", "report.py")
BASE = ("x11", "none", "host")   # the X display, "measure nothing" and the live desktop are not compositors: shared code may name them
INJECTORS = os.path.join(ROOT, "docker", "injectors")


def test_every_module_is_a_plugin_named_after_its_file():
    files = sorted(f[:-3] for f in os.listdir(os.path.dirname(probes.__file__)) if f.endswith(".py") and f[:-3] not in probes.NOT_PLUGINS + ("__init__",))
    assert sorted(n for n in probes.plugins() if n != "none") == files
    for name, p in probes.plugins().items():
        assert isinstance(p, Plugin) and p.name == name
        probe = p.make_probe(None, None) if name not in ("x11", "gnome") else Probe()
        try: assert isinstance(probe, Probe)
        finally: probe.close()   # a kwin probe starts dbus-monitor on the session bus: left open, it outlived the test run (#134)


def test_registry_and_injectors_come_from_the_plugins():
    assert set(registry.PROBES) == set(probes.plugins())
    assert set(registry.WINDOW_PROBES) == {"x11", "kwin", "sway", "weston", "gnome"}
    assert fakeinput.BINARIES == {"fakeinput": "uitest-fakeinput", "virtual": "uitest-wlrinput", "shell": "uitest-shellinput",
                                  "vnc": "uitest-vncinput"}


def _found_with(monkeypatch, tmp_path, name, text):
    (tmp_path / (name + ".py")).write_text(text)
    monkeypatch.setattr(probes, "__path__", list(probes.__path__) + [str(tmp_path)])
    monkeypatch.setattr(probes, "_found", None)
    monkeypatch.delitem(__import__("sys").modules, "oolite_ui_test_framework.probes." + name, raising=False)
    try: return probes.plugins()
    finally: probes._found = None


def test_a_new_module_is_found_without_changing_shared_code(monkeypatch, tmp_path):
    found = _found_with(monkeypatch, tmp_path, "labwcx", "from oolite_ui_test_framework.probes.common import NullProbe, Plugin\n"
                        "PLUGIN = Plugin(name='labwcx', make_probe=lambda env, backend, **kw: NullProbe(), injectors={'labwcx-keys': 'x'})\n")
    assert "labwcx" in found and found["labwcx"].injectors == {"labwcx-keys": "x"}


@pytest.mark.parametrize("text, says", [
    ("X = 1\n", "no PLUGIN = Plugin(...)"),
    ("from oolite_ui_test_framework.probes.common import NullProbe, Plugin\nPLUGIN = Plugin(name='other', make_probe=None)\n", "must be the module's name"),
    ("import no_such_module_anywhere\n", "cannot be imported"),
])
def test_a_broken_module_stops_with_its_file_named(monkeypatch, tmp_path, text, says):
    with pytest.raises(probes.PluginError) as e: _found_with(monkeypatch, tmp_path, "brokenx", text)
    assert "brokenx.py" in str(e.value) and says in str(e.value)


def _string_literals(path):
    """String constants in code, leaving out docstrings."""
    tree = ast.parse(open(path).read()); docs = set()
    for n in ast.walk(tree):
        if isinstance(n, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and n.body and isinstance(n.body[0], ast.Expr) \
                and isinstance(n.body[0].value, ast.Constant):
            docs.add(id(n.body[0].value))
    return [(n.lineno, n.value) for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs]


@pytest.mark.parametrize("module", SHARED)
def test_shared_code_names_no_compositor(module):
    names = [n for n in list(probes.plugins()) + list(registry.families(registry.load()[0])) if n not in BASE]
    path = os.path.join(PKG, module); src = open(path).read()
    hits = [(line, s) for line, s in _string_literals(path) if s in names]
    imports = [n for n in names if "probes.%s" % n in src or "probes import %s" % n in src]
    assert not hits and not imports, "%s chooses by a compositor's name: %s %s (#111: the probe module declares it instead)" % (module, hits, imports)


def test_observe_prints_observe_sh_json_that_parse_observe_reads_back():
    o = Obs(framed=1, focused=1, outer=(320, 150, 1280, 757), client=(320, 187, 1280, 720), mon=(0, 0, 1920, 1080), fullscreen=0, source="compositor")
    back = parse_observe(observe_cmd.to_observe_json(o, (1920, 1080)))
    assert (back.framed, back.focused, back.outer, back.client, back.fullscreen, back.mon) == (1, 1, o.outer, o.client, 0, o.mon)
    assert parse_observe(observe_cmd.to_observe_json(None, (1920, 1080))) is None
    assert parse_observe(observe_cmd.to_observe_json(Obs(), (1920, 1080))) is None


def test_observe_command(monkeypatch, capsys):
    found = dict(probes.plugins(), fake=Plugin(name="fake", make_probe=lambda env, backend, **kw: type("P", (Probe,), {
        "observe": lambda self, missing=None: Obs(framed=0, focused=1, outer=(0, 0, 800, 600), client=(0, 0, 800, 600), fullscreen=1)})()))
    monkeypatch.setattr(observe_cmd, "plugins", lambda: found)
    observe_cmd.main(["observe", "fake", "--wait", "0", "--settle", "0"], env={"UITEST_SCREEN": "800x600"})
    o = parse_observe(capsys.readouterr().out.strip())
    assert (o.framed, o.focused, o.fullscreen, o.client) == (0, 1, 1, (0, 0, 800, 600))
    with pytest.raises(SystemExit, match="no game window after 0 s"):
        observe_cmd.main(["observe", "none", "--wait", "0"], env={"UITEST_SCREEN": "800x600"})
    assert parse_observe(capsys.readouterr().out.strip()) is None   # the JSON is printed first, for the stage script to read
    with pytest.raises(SystemExit, match="no probe 'nosuch'"): observe_cmd.main(["observe", "nosuch"], env={})
    with pytest.raises(SystemExit, match="UITEST_SCREEN is not WxH"): observe_cmd.main(["observe", "none", "--wait", "0"], env={})
    assert isinstance(NullProbe().observe(), Obs)


def _declared_injectors():
    return {mode: binary for p in probes.plugins().values() for mode, binary in p.injectors.items()}


def test_every_injector_a_plugin_names_is_built_from_its_own_folder():
    """A keys mode's binary comes from docker/injectors/<mode>/build.sh (the Wayland image), or ships ready-made in stages/bin (the
    stage images, which do not use Dockerfile.wayland), and nowhere else."""
    for mode, binary in _declared_injectors().items():
        build = os.path.join(INJECTORS, mode, "build.sh")
        staged = os.path.join(ROOT, "stages", "bin", binary)
        assert os.path.exists(build) or os.path.exists(staged), \
            "keys mode %r: add docker/injectors/%s/build.sh that installs /usr/local/bin/%s" % (mode, mode, binary)
        if os.path.exists(build):
            text = open(build).read()
            assert "/usr/local/bin/%s" % binary in text and "test -x /usr/local/bin/%s" % binary in text, \
                "docker/injectors/%s/build.sh must install /usr/local/bin/%s and end by checking it (test -x)" % (mode, binary)
            assert os.access(build, os.X_OK), "docker/injectors/%s/build.sh is not executable" % mode


def test_every_injector_folder_belongs_to_a_keys_mode_a_plugin_declares():
    folders = sorted(f for f in os.listdir(INJECTORS) if os.path.isdir(os.path.join(INJECTORS, f)))
    assert folders and set(folders) <= set(_declared_injectors()), \
        "docker/injectors/ has %s, but the plugins declare keys modes %s" % (folders, sorted(_declared_injectors()))


def test_the_wayland_image_names_no_injector():
    """Dockerfile.wayland runs every docker/injectors/*/build.sh: adding an injector is adding a folder (#121)."""
    text = open(os.path.join(ROOT, "docker", "Dockerfile.wayland")).read()
    names = set(_declared_injectors().values()) | {f for d in os.listdir(INJECTORS) for f in os.listdir(os.path.join(INJECTORS, d))
                                                  if f != "build.sh"}
    hits = sorted(n for n in names if n in text)
    assert not hits, "Dockerfile.wayland names %s: build it from its docker/injectors/<mode>/build.sh instead" % hits
