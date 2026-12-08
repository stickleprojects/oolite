"""uitest-vncinput (docker/injectors/vnc/vncinput.py, #53): the RFB messages it sends, the screenshot it reads back, and its command loop, against a
fake socket. The login itself (VeNCrypt over TLS) was checked against weston 15.0.1 with neatvnc 1.0.3 in the wayland image."""
import importlib.util
import io
import os
import struct

import pytest

from oolite_ui_test_framework import fakeinput

PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "docker", "injectors", "vnc", "vncinput.py")
spec = importlib.util.spec_from_file_location("vncinput", PATH)
vi = importlib.util.module_from_spec(spec)
spec.loader.exec_module(vi)


class Sock:
    """Records what is sent; recv() hands out `incoming` in order."""
    def __init__(self, incoming=b""):
        self.sent = []; self.incoming = bytearray(incoming)
    def sendall(self, b): self.sent.append(bytes(b))
    def recv(self, n):
        b = bytes(self.incoming[:n]); del self.incoming[:n]; return b


def client(incoming=b"", w=4, h=2):
    v = object.__new__(vi.Vnc); v.s = Sock(incoming); v.mask = 0; v.x = v.y = 0; v.w, v.h = w, h
    return v


def test_every_key_the_framework_sends_has_a_keysym():
    assert set(fakeinput.CODES.values()) <= set(vi.KEYSYMS)
    assert vi.KEYSYMS[fakeinput.code("F12")] == 0xffc9 and vi.KEYSYMS[fakeinput.code("Down")] == 0xff54
    assert vi.KEYSYMS[fakeinput.code("F1")] == 0xffbe and vi.KEYSYMS[fakeinput.code("1")] == ord("1")


def test_keys_are_rfb_key_events():
    v = client(); v.key(fakeinput.code("Down"), True); v.key(fakeinput.code("Down"), False)
    assert v.s.sent == [struct.pack(">BBxxI", 4, 1, 0xff54), struct.pack(">BBxxI", 4, 0, 0xff54)]
    with pytest.raises(ValueError): v.key(999, True)


def test_the_pointer_keeps_its_buttons_while_it_moves():
    v = client(); v.move(100, 50); v.button(fakeinput.BTN_LEFT, True); v.move(101, 50); v.button(fakeinput.BTN_LEFT, False)
    assert v.s.sent == [struct.pack(">BBHH", 5, m, x, 50) for m, x in ((0, 100), (1, 100), (1, 101), (0, 101))]


def test_frame_assembles_raw_rectangles_into_the_whole_output():
    """Two rectangles (top row, bottom row) of a 4x2 output, after a Bell the client must skip."""
    px = lambda b, g, r: bytes([b, g, r, 0])
    top = px(1, 2, 3) * 4; bottom = px(4, 5, 6) * 4
    msg = (bytes([2]) + bytes([0, 0]) + struct.pack(">H", 2)
           + struct.pack(">HHHHi", 0, 0, 4, 1, 0) + top + struct.pack(">HHHHi", 0, 1, 4, 1, 0) + bottom)
    v = client(msg)
    w, h, data = v.frame()
    assert (w, h) == (4, 2) and data == top + bottom
    assert v.s.sent == [struct.pack(">BBHHHH", 3, 0, 0, 0, 4, 2)]   # one non-incremental request for the whole output


def test_frame_refuses_an_encoding_it_did_not_ask_for():
    v = client(bytes([0, 0]) + struct.pack(">H", 1) + struct.pack(">HHHHi", 0, 0, 4, 2, 16))
    with pytest.raises(RuntimeError, match="encoding 16"): v.frame()


def test_shot_writes_a_png_in_rgb(tmp_path):
    from PIL import Image
    v = client(bytes([0, 0]) + struct.pack(">H", 1) + struct.pack(">HHHHi", 0, 0, 2, 1, 0) + bytes([10, 20, 30, 0, 40, 50, 60, 0]), w=2, h=1)
    p = str(tmp_path / "s.png"); v.shot(p)
    with Image.open(p) as im: rgb = im.convert("RGB")
    assert [rgb.getpixel((0, 0)), rgb.getpixel((1, 0))] == [(30, 20, 10), (60, 50, 40)]


def test_command_loop_answers_each_line():
    calls = []
    class V:
        def key(self, c, d): calls.append(("key", c, d))
        def move(self, x, y): calls.append(("move", x, y))
        def button(self, c, d): calls.append(("button", c, d))
        def shot(self, p): calls.append(("shot", p))
    out = io.StringIO()
    vi.run(V(), ["press 108", "release 108", "move 10 20", "down 0x110", "up 0x110", "shot /tmp/x.png", "ping", "", "bogus", "press"], out)
    assert calls == [("key", 108, True), ("key", 108, False), ("move", 10, 20), ("button", 0x110, True), ("button", 0x110, False),
                     ("shot", "/tmp/x.png")]
    assert out.getvalue().splitlines() == ["ok"] * 7 + ["error: unknown command 'bogus'", "error: list index out of range"]


def test_cannot_log_in_answers_with_the_reason_and_exits_3(monkeypatch, capsys):
    """The session's first command (ping) gets the reason as its answer, which fakeinput.send raises."""
    monkeypatch.setattr(vi, "connect_with_retry", lambda make: (_ for _ in ()).throw(ConnectionRefusedError(111, "Connection refused")))
    assert vi.main(env={}) == 3
    assert capsys.readouterr().out.startswith("error: weston's VNC seat cannot be reached: ")


def test_connect_retries_until_weston_listens():
    tries = []
    def make():
        tries.append(1)
        if len(tries) < 3: raise ConnectionRefusedError()
        return "connected"
    assert vi.connect_with_retry(make, sleep=lambda s: None) == "connected" and len(tries) == 3
    with pytest.raises(ConnectionRefusedError): vi.connect_with_retry(lambda: (_ for _ in ()).throw(ConnectionRefusedError()), tries=2, sleep=lambda s: None)


def test_the_framework_runs_it_for_keys_vnc():
    assert fakeinput.BINARIES["vnc"] == "uitest-vncinput"
