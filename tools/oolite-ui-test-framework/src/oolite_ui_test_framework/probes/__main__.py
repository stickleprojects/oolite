"""`python -m oolite_ui_test_framework.probes observe NAME`: one observation by probe NAME, printed as observe.sh's JSON line
(stages/README.md, "observe.sh output"), so stage scripts can call any probe (#80 step 2c). Fields the probe cannot measure are
printed as false or 0, since that format has no "unknown". The screen size is the probe's monitor, else $UITEST_SCREEN (WxH)."""
import json
import os
import re
import sys

from . import plugins


def to_observe_json(o, screen):
    """Obs (or None: no game window) -> observe.sh's JSON line. `screen`: (w, h)."""
    if o is None or o.outer is None:
        return json.dumps({"screen": list(screen), "game": False, "windows": []})
    outer = list(o.outer); content = list(o.client or o.outer)
    title_bar = max(0, content[1] - outer[1]) if o.client is not None else int(bool(o.framed))
    win = {"client": "x11" if o.source == "x11" else "wayland", "decorated": bool(o.framed), "focus": bool(o.focused),
           "fullscreen": bool(o.fullscreen), "maximized": False, "title_bar": title_bar,
           "frame": outer, "buffer": content, "content": content}
    return json.dumps({"screen": list(screen), "game": True, "windows": [win]})


def screen_size(o, env):
    if o is not None and o.mon is not None: return o.mon[2], o.mon[3]
    m = re.fullmatch(r"(\d+)x(\d+)", env.get("UITEST_SCREEN", ""))
    if not m: raise SystemExit("probes observe: the probe gave no monitor, and UITEST_SCREEN is not WxH (e.g. 1920x1080)")
    return int(m[1]), int(m[2])


def main(argv=None, env=None):
    argv = sys.argv[1:] if argv is None else argv; env = dict(os.environ if env is None else env)
    if len(argv) != 2 or argv[0] != "observe":
        raise SystemExit("usage: python -m oolite_ui_test_framework.probes observe NAME   (NAME: %s)" % ", ".join(plugins()))
    p = plugins().get(argv[1])
    if p is None: raise SystemExit("probes observe: no probe %r (have: %s)" % (argv[1], ", ".join(plugins())))
    o = p.make_probe(env, None).observe()
    print(to_observe_json(o, screen_size(o, env)))


if __name__ == "__main__":
    main()
