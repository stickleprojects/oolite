"""ui.components.crosshair: the game's pointer crosshair, found in screenshots of the title menu from several desktops (#128)."""
import os

from oolite_ui_test_framework import png, screen
from oolite_ui_test_framework.ui.components import crosshair

FIX = os.path.join(os.path.dirname(__file__), "fixtures")


def shot(name):
    w, h, rgb = png.read_png(os.path.join(FIX, name))
    return screen.Shot(w, h, rgb)


def test_crosshair_at_the_centre_where_it_starts():
    s = shot("title-menu-1280x720.png")
    assert crosshair.pixels_near(s, 640, 360) == crosshair.PIXELS
    assert crosshair.at(s, 640, 360) and not crosshair.at(s, 642, 645)


def test_crosshair_where_the_pointer_was_moved():
    s = shot("title-menu-kwin-x11-1280x720.png")        # after a click on row 4
    assert crosshair.at(s, 640, 645) and not crosshair.at(s, 640, 360)


def test_no_crosshair_on_a_black_screen():
    assert not crosshair.at(screen.Shot(64, 64, bytes(64 * 64 * 3)), 32, 32)
