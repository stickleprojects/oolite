"""xpointer (#128): where the X server has the pointer, for the diagnostics of a click that never reached the game. Fake X objects."""
from oolite_ui_test_framework import xpointer


class Win:
    def __init__(self, wid, cls=None, child=None): self.id, self.cls, self.child = wid, cls, child
    def get_wm_class(self): return ("oolite", self.cls) if self.cls else None
    def query_pointer(self): return type("Q", (), {"child": self.child, "root_x": 0, "root_y": 0})()


class Display:
    def __init__(self, child, x=960, y=841): self.child, self.x, self.y, self.closed = child, x, y, False
    def screen(self): return type("S", (), {"root": type("R", (), {"query_pointer": lambda r: type("Q", (), {"child": self.child, "root_x": self.x, "root_y": self.y})()})()})()
    def close(self): self.closed = True


def test_no_x_server_says_nothing():
    assert xpointer.view(env={}) == ""


def test_the_window_under_the_pointer_is_the_first_with_a_class_from_the_root_down():
    d = Display(Win(0x400001, None, Win(0x400002, "Oolite")))   # a frame with no class, the game's window inside it
    assert xpointer.view(d, {"DISPLAY": ":1"}) == "X server: pointer at (960, 841), over Oolite" and d.closed
    # mutter frames an X client in a named window of its own: the game inside it is what the pointer is over (seen in CI, #128)
    assert xpointer.view(Display(Win(0x400001, "mutter-x11-frames", Win(0x600002, "oolite"))), {"DISPLAY": ":1"}).endswith("over oolite")
    assert xpointer.view(Display(Win(0x400001)), {"DISPLAY": ":1"}) == "X server: pointer at (960, 841), over an unnamed window 0x400001"
    assert xpointer.view(Display(None, 0, 0), {"DISPLAY": ":1"}) == "X server: pointer at (0, 0), over no window (the root)"


def test_an_x_error_is_reported_not_raised():
    class Broken(Display):
        def screen(self): raise RuntimeError("connection lost")
    assert xpointer.view(Broken(None), {"DISPLAY": ":1"}) == "X server: unknown (connection lost)"
