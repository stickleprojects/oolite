"""Window probes, one module per compositor (#111). Each module declares a PLUGIN (common.Plugin); plugins() finds them by itself, so
adding a compositor is one new module here, its tests and its table in environments.toml, with no change to shared code.

  x11     X11 / XWayland: python-xlib, or xwininfo/xprop/xdotool when python-xlib is missing
  kwin    KWin (X11 or Wayland) through its scripting D-Bus API
  sway    sway IPC (swaymsg get_tree)
  weston  weston's debug scene graph, with a VNC seat
  gnome   GNOME Shell, through the stages' observe.sh: kind "stages" environments
  ask     asks the user y/n questions for whatever is still unknown (interactive, host mode)
  none    measures nothing (compositors with no outside view); built in

`python -m oolite_ui_test_framework.probes observe SPEC ...` prints the game window as observe.sh's JSON line: every desktop's
observe.sh but GNOME's calls it (__main__.py, #80)."""
import importlib
import pkgutil

from .common import NullProbe, Plugin

NOT_PLUGINS = ("common", "__main__")
NONE = Plugin(name="none", make_probe=lambda env, backend, **kw: NullProbe())
_found = None


class PluginError(RuntimeError):
    """A module in this package that is not a valid probe plugin; the message names the file and what is wrong."""


def plugins():
    """{name: Plugin} of every module in this package, plus the built-in "none". Found once, then reused."""
    global _found
    if _found is None:
        found = {NONE.name: NONE}
        for m in sorted(pkgutil.iter_modules(__path__), key=lambda m: m.name):
            if m.name in NOT_PLUGINS: continue
            where = "%s/%s.py" % (__path__[0], m.name)
            try: mod = importlib.import_module("." + m.name, __name__)
            except Exception as e: raise PluginError("%s: cannot be imported (%s: %s)" % (where, type(e).__name__, e)) from e
            p = getattr(mod, "PLUGIN", None)
            if not isinstance(p, Plugin): raise PluginError("%s: no PLUGIN = Plugin(...) (see probes/common.py, class Plugin)" % where)
            if p.name != m.name: raise PluginError("%s: PLUGIN.name is %r; it must be the module's name, %r" % (where, p.name, m.name))
            found[p.name] = p
        _found = found
    return _found


def names():
    """Probe names environments.toml may use."""
    return tuple(plugins())


def window_state_names():
    """Probes that report the window's size and full-screen state, which the F12 tests are judged by."""
    return tuple(n for n, p in plugins().items() if p.sees_window_state)


def injectors():
    """{keys mode: injector binary}, from every plugin. Two plugins naming the same keys mode is an error."""
    out = {}
    for p in plugins().values():
        for mode, binary in p.injectors.items():
            if mode in out: raise PluginError("keys mode %r is declared by two probe plugins" % mode)
            out[mode] = binary
    return out
