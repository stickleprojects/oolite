#!/usr/bin/env python3
"""weston_scene.py DIR: one line per game window in each `weston-debug scene-graph` sample (sg-NN.txt) that
investigate/weston-scene.sh saved in DIR (docs/investigating.md, #123).

For each sample: the game's top-level windows (surface ID, title, position) and, under each, the subsurfaces the same client has
there, which is what libdecor draws (title bar, borders, the invisible resize border), each with its position, whether weston has it
mapped ("unmapped" = hidden: libdecor-rs 0.1.3 hides a frame this way, #126) and whether it has a buffer attached ("no buffer" =
nothing drawn). Last, what the weston probe makes of the sample
(probes.weston.parse_weston_scene: framed, outer, client), so a probe result can be checked against the dump it came from."""
import glob
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
from oolite_ui_test_framework.probes.weston import WESTON_POS, WESTON_UNMAPPED, WESTON_VIEW, parse_weston_scene   # noqa: E402

BUFFER = re.compile(r"^\s+(SHM buffer|dmabuf buffer|EGL buffer|solid-colour surface|\[buffer not available\])")
SIZE = re.compile(r"^\s+width: (\d+), height: (\d+)")


def views(text):
    """[{role, pid, sid, label, pos, buffer, mapped}] in dump order. buffer: 'WxH', 'solid' or '' (none attached)."""
    out = []; cur = None
    for line in text.splitlines():
        m = WESTON_VIEW.match(line)
        if m:
            cur = {"role": m[1], "pid": int(m[2]), "sid": int(m[3]), "label": m[4], "pos": None, "buffer": "", "mapped": True}; out.append(cur); continue
        if cur is None: continue
        if WESTON_UNMAPPED.match(line): cur["mapped"] = False; continue
        p = WESTON_POS.match(line)
        if p and cur["pos"] is None:
            x0, y0, x1, y1 = (int(v) for v in p.groups()); cur["pos"] = (x0, y0, x1 - x0, y1 - y0); continue
        b = BUFFER.match(line)
        if b: cur["buffer"] = "solid" if "solid" in b[1] else "attached" if "not available" not in b[1] else ""; continue
        s = SIZE.match(line)
        if s and cur["buffer"] == "attached": cur["buffer"] = "%sx%s" % s.groups()
    return out


def rect(r):
    return "%dx%d+%d+%d" % (r[2], r[3], r[0], r[1]) if r else "?"


def summarise(text):
    """Lines describing the game's windows in one dump."""
    vs = views(text); lines = []
    for i, v in enumerate(vs):
        if v["role"] != "xdg_toplevel" or not re.search("oolite", v["label"], re.I): continue
        title = re.sub(r"^top-level window '(.*)' of .*$", r"\1", v["label"])
        lines.append("  window %d '%s' at %s, buffer %s" % (v["sid"], title[:40], rect(v["pos"]), v["buffer"] or "none"))
        for s in vs[i + 1:]:
            if s["role"] != "wl_subsurface" or s["pid"] != v["pid"]: break
            lines.append("    subsurface %d at %s, %s%s" % (s["sid"], rect(s["pos"]), "" if s["mapped"] else "unmapped, ",
                                                           "buffer " + s["buffer"] if s["buffer"] else "no buffer"))
    o = parse_weston_scene(text)
    lines.append("  probe: " + ("no game window" if o is None else "framed=%s outer=%s client=%s window=%s" % (o.framed, rect(o.outer), rect(o.client), o.win)))
    return lines


def main(argv):
    if len(argv) != 1 or not os.path.isdir(argv[0]):
        sys.exit("usage: weston_scene.py DIR   (DIR: a folder investigate/weston-scene.sh wrote, with sg-NN.txt files)")
    files = sorted(glob.glob(os.path.join(argv[0], "sg-*.txt")))
    if not files: sys.exit("weston_scene.py: no sg-NN.txt in %s" % argv[0])
    for f in files:
        name = os.path.basename(f)[:-4]; shot = os.path.join(argv[0], name.replace("sg-", "shot-") + ".png")
        print("%s%s" % (name, "  (screenshot %s)" % os.path.basename(shot) if os.path.exists(shot) else ""))
        print("\n".join(summarise(open(f, errors="replace").read())))


if __name__ == "__main__":
    main(sys.argv[1:])
