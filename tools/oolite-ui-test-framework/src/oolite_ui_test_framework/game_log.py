"""The game's own logs (Latest.log, and out.log for what it printed), read in one place.

What they are used for, and what not:
  - evidence that an input ARRIVED: key presses, with key logging turned on by scenarios.add_key_logging (Oolite's own
    input.keyMapping.keyPress log class, no game change). Used to explain a failure ("the game logged 0 key presses") and to decide
    what the harness does next (send the fallback F12 only if the game never saw the first). And the mouse motion SDL handed the game,
    with SDL's own event logging (SDL_EVENT_LOGGING, out.log; no game change), where a click's pointer is followed hop by hop (#128).
  - what the game ASKED for: the window size it requested, and GL errors it reported.
  - never the verdict on what the player sees. Whether the window is framed, focused, centred, full screen or showing the menu is judged
    from the window manager and the screenshot: in #773 the game logged nothing wrong while it had no title bar and no focus.
The game writes Latest.log about every 2 s, so a line can lag the event by that much."""
import os
import re

# SDL3 logs every event it handles to the game's stderr (out.log) with this set; 2 includes mouse motion. Only for the GNOME stages
# cells, which follow a click's pointer hop by hop (#128): it is a line per event for the whole launch.
SDL_EVENT_LOGGING = {"SDL_EVENT_LOGGING": "2"}
_SDL_MOTION = re.compile(r"SDL EVENT: SDL_EVENT_MOUSE_MOTION \(.*? x=(-?[\d.e+-]+) y=(-?[\d.e+-]+)")

SCANCODE = {"F12": 69, "Down": 81, "Up": 82, "Return": 40, "Escape": 41}   # SDL scancodes, as the game logs them


def texts(game, names=("Latest.log",)):
    """[(file name, text)] of the game's logs in its run folder, [] without one."""
    d = getattr(game, "dir", None); out = []
    if not d: return out
    for root, _, files in os.walk(d):
        for f in files:
            if f in names:
                try: out.append((f, open(os.path.join(root, f), errors="replace").read()))
                except OSError: pass
    return out


def keydowns(game, key=None):
    """Key presses the game has logged so far (all, or only `key`, a name from SCANCODE), None without a game log."""
    t = [x for n, x in texts(game) if n == "Latest.log"]
    if not t: return None
    want = "Keydown scancode = %d," % SCANCODE[key] if key else "Keydown scancode"
    return sum(want in line for line in t[0].splitlines())


def out_log_size(game):
    """How long the game's out.log is now (a mark for sdl_motion_since), None without one."""
    d = getattr(game, "dir", None)
    if not d: return None
    try: return os.path.getsize(os.path.join(d, "out.log"))
    except OSError: return None


def sdl_motion_since(game, mark):
    """'SDL in the game got N mouse motion events, the last at (x, y)' from the out.log lines written since `mark`
    (out_log_size), or that it got none; '' without a mark or when SDL logs no events at all (SDL_EVENT_LOGGING not set, or an
    SDL that does not honour it), so a missing log is never read as missing motion."""
    if mark is None: return ""
    try:
        with open(os.path.join(game.dir, "out.log"), "rb") as f:
            whole = f.read()
    except OSError:
        return ""
    if b"SDL EVENT: " not in whole: return ""
    new = whole[mark:].decode(errors="replace")
    hits = [m.groups() for m in _SDL_MOTION.finditer(new)]
    if not hits: return "SDL in the game got no mouse motion"
    x, y = hits[-1]
    return "SDL in the game got %d mouse motion event%s, the last at (%g, %g)" % (len(hits), "" if len(hits) == 1 else "s", float(x), float(y))
