"""The game's pointer crosshair: four light-blue arms, 64 pixels of (153, 153, 255) around an empty middle, about 26 px across, drawn
where the game thinks the pointer is. It starts at the window centre, so a crosshair that stays there after the pointer moved means
the pointer never reached the game (#128). The same on every desktop in tests/fixtures."""

COLOUR = (153, 153, 255)
TOLERANCE = 8           # per channel: the colour is drawn flat, this only allows for capture rounding
PIXELS = 64             # the whole cross
RADIUS = 16             # a box this far each side of a point holds the whole cross when it is drawn there



def pixels_near(shot, x, y, radius=RADIUS):
    """How many crosshair-coloured pixels are within `radius` of (x, y) in the window."""
    n = 0
    for py in range(max(0, y - radius), min(shot.h, y + radius + 1)):
        for px in range(max(0, x - radius), min(shot.w, x + radius + 1)):
            r, g, b = shot.pixel(px, py)
            if abs(r - COLOUR[0]) <= TOLERANCE and abs(g - COLOUR[1]) <= TOLERANCE and abs(b - COLOUR[2]) <= TOLERANCE: n += 1
    return n


def at(shot, x, y):
    """Is the crosshair drawn at (x, y)? At least half of it in the box around that point (menu text can hide some of it)."""
    return pixels_near(shot, x, y) >= PIXELS // 2
