#!/usr/bin/env python3
"""uitest-vncinput: keys, the mouse and screenshots for headless weston, through weston's own VNC backend (#53).

weston --backend=headless has no input devices: its seat has no keyboard, so no window ever gets keyboard focus, and a native Wayland
client cannot be sent a key at all. weston --backend=vnc is just as headless, but each VNC client is a real seat with a keyboard and a
pointer. This program is that client. It reads the same commands as the other injectors (fakeinput.py) on stdin, one per line, and
answers each with "ok" (or "error: ...") once the server has it:
    press CODE / release CODE   a key, as a Linux evdev code (fakeinput.CODES)
    move X Y                    the pointer to (X, Y) in output pixels
    down BUTTON / up BUTTON     a mouse button, as a Linux evdev code (0x110 = left)
    shot PATH                   the whole output as a PNG at PATH (weston-native has no other screenshot path, #44)
    ping                        nothing: answers once the login is done (the session connects this way before the game starts)
It stays connected until stdin closes. weston makes a seat for each VNC client and removes it when the client leaves, which takes
the keyboard focus away and can take weston down (weston-desktop-shell fails on the vanished seat): so one connection per session.
When it cannot log in it prints the reason as the answer to the first command and exits 3.

Login: weston's VNC needs TLS and a PAM user (`--vnc-tls-cert`/`--vnc-tls-key`; it then offers VeNCrypt X509Plain). neatvnc 1.0.3's
Apple Diffie-Hellman login aborts the whole compositor (mpz_set on a key it never initialised, then GMP divides by zero), so this
client uses VeNCrypt only. The user and password come from UITEST_VNC_USER / UITEST_VNC_PASSWORD (the image sets root's password for
this; see docker/Dockerfile.wayland), the port from UITEST_VNC_PORT."""
import os
import socket
import ssl
import struct
import sys
import time

VENCRYPT, X509PLAIN, TLSPLAIN = 19, 262, 259

# Linux evdev code -> X keysym (RFB sends keysyms)
KEYSYMS = {1: 0xff1b, 28: 0xff0d, 57: 0x20, 103: 0xff52, 105: 0xff51, 106: 0xff53, 108: 0xff54, 15: 0xff09, 14: 0xff08,
           **{58 + i: 0xffbd + i for i in range(1, 11)}, 87: 0xffc8, 88: 0xffc9,
           **{n: ord(c) for c, n in zip("1234567890", range(2, 12))}}
BUTTONS = {0x110: 1, 0x111: 4, 0x112: 2}   # evdev BTN_LEFT/RIGHT/MIDDLE -> RFB button mask bit


class Vnc:
    def __init__(self, host, port, user, password, connect=socket.create_connection, timeout=10):
        self.s = connect((host, port), timeout=timeout)
        self.mask = 0; self.x = self.y = 0
        self.rx(12); self.s.sendall(b"RFB 003.008\n")
        n = self.rx(1)[0]
        if n == 0: raise RuntimeError("VNC server refused: %s" % self.rx(struct.unpack(">I", self.rx(4))[0]).decode(errors="replace"))
        types = list(self.rx(n))
        if VENCRYPT not in types:
            raise RuntimeError("VNC server offers no VeNCrypt login (security types %s): is weston started with --vnc-tls-cert and --vnc-tls-key?" % types)
        self.s.sendall(bytes([VENCRYPT]))
        self.rx(2); self.s.sendall(bytes([0, 2]))
        if self.rx(1)[0] != 0: raise RuntimeError("VNC server refused VeNCrypt 0.2")
        k = self.rx(1)[0]; subs = struct.unpack(">%dI" % k, self.rx(4 * k))
        sub = X509PLAIN if X509PLAIN in subs else TLSPLAIN if TLSPLAIN in subs else None
        if sub is None: raise RuntimeError("VNC server offers no username/password VeNCrypt subtype (%s)" % list(subs))
        self.s.sendall(struct.pack(">I", sub))
        if self.rx(1)[0] != 1: raise RuntimeError("VNC server refused VeNCrypt subtype %d" % sub)
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT); ctx.check_hostname = False; ctx.verify_mode = ssl.CERT_NONE   # the test container's own self-signed certificate
        if sub == TLSPLAIN: ctx.set_ciphers("aNULL:@SECLEVEL=0")
        self.s = ctx.wrap_socket(self.s)
        self.s.sendall(struct.pack(">II", len(user), len(password)) + user.encode() + password.encode())
        if struct.unpack(">I", self.rx(4))[0] != 0:
            why = self.rx(struct.unpack(">I", self.rx(4))[0]).decode(errors="replace")
            raise RuntimeError("VNC login as %r failed: %s (check UITEST_VNC_USER / UITEST_VNC_PASSWORD)" % (user, why))
        self.s.sendall(bytes([1]))   # ClientInit: shared
        self.w, self.h = struct.unpack(">HH", self.rx(4)); self.rx(16); self.rx(struct.unpack(">I", self.rx(4))[0])
        # 32 bits per pixel, little-endian, red in bits 16-23: each pixel arrives as B, G, R, X. Raw encoding only.
        self.s.sendall(struct.pack(">BxxxBBBBHHHBBBxxx", 0, 32, 24, 0, 1, 255, 255, 255, 16, 8, 0))
        self.s.sendall(struct.pack(">BxHi", 2, 1, 0))

    def rx(self, n):
        b = bytearray()
        while len(b) < n:
            c = self.s.recv(min(n - len(b), 1 << 20))
            if not c: raise RuntimeError("the VNC server closed the connection")
            b += c
        return bytes(b)

    def key(self, code, down):
        if code not in KEYSYMS: raise ValueError("no keysym for evdev code %d" % code)
        self.s.sendall(struct.pack(">BBxxI", 4, 1 if down else 0, KEYSYMS[code]))

    def move(self, x, y):
        self.x, self.y = x, y; self._pointer()

    def button(self, code, down):
        if code not in BUTTONS: raise ValueError("no VNC button for evdev code %#x" % code)
        self.mask = self.mask | BUTTONS[code] if down else self.mask & ~BUTTONS[code]; self._pointer()

    def _pointer(self):
        self.s.sendall(struct.pack(">BBHH", 5, self.mask, max(0, self.x), max(0, self.y)))

    def frame(self):
        """The whole output: (w, h, BGRX bytes)."""
        self.s.sendall(struct.pack(">BBHHHH", 3, 0, 0, 0, self.w, self.h))
        buf = bytearray(self.w * self.h * 4); got = 0
        while got < self.w * self.h:   # a non-incremental request is answered with rectangles that cover the whole output
            t = self.rx(1)[0]
            if t == 0:
                self.rx(1); n = struct.unpack(">H", self.rx(2))[0]
                for _ in range(n):
                    x, y, w, h, enc = struct.unpack(">HHHHi", self.rx(12))
                    if enc == -223:   # DesktopSize: the output changed size
                        self.w, self.h = w, h; return self.frame()
                    if enc != 0: raise RuntimeError("VNC server sent encoding %d, not Raw" % enc)
                    data = self.rx(w * h * 4)
                    for row in range(h):
                        o = ((y + row) * self.w + x) * 4
                        buf[o:o + w * 4] = data[row * w * 4:(row + 1) * w * 4]
                    got += w * h
            elif t == 2: pass   # Bell
            elif t == 3: self.rx(3); self.rx(struct.unpack(">I", self.rx(4))[0])   # ServerCutText
            else: raise RuntimeError("unexpected VNC message type %d" % t)
        return self.w, self.h, bytes(buf)

    def shot(self, path):
        from PIL import Image
        w, h, data = self.frame()
        Image.frombuffer("RGBX", (w, h), data, "raw", "BGRX", 0, 1).convert("RGB").save(path)


def connect_with_retry(make, tries=40, wait=0.25, sleep=time.sleep):
    """weston opens its VNC port a moment after its Wayland socket."""
    for i in range(tries):
        try: return make()
        except (ConnectionRefusedError, FileNotFoundError):
            if i == tries - 1: raise
            sleep(wait)


def run(vnc, lines, out):
    for line in lines:
        parts = line.split()
        if not parts: continue
        try:
            cmd, args = parts[0], parts[1:]
            if cmd in ("press", "release"): vnc.key(int(args[0], 0), cmd == "press")
            elif cmd == "move": vnc.move(int(args[0]), int(args[1]))
            elif cmd in ("down", "up"): vnc.button(int(args[0], 0), cmd == "down")
            elif cmd == "shot": vnc.shot(args[0])
            elif cmd == "ping": pass
            else: raise ValueError("unknown command %r" % cmd)
            out.write("ok\n")
        except (ValueError, IndexError, RuntimeError, OSError) as e:
            out.write("error: %s\n" % e)
        out.flush()


def main(env=None):
    env = os.environ if env is None else env
    try:
        vnc = connect_with_retry(lambda: Vnc("127.0.0.1", int(env.get("UITEST_VNC_PORT", "5900")), env.get("UITEST_VNC_USER", "root"),
                                             env.get("UITEST_VNC_PASSWORD", "uitest")))
    except (OSError, RuntimeError) as e:
        sys.stdout.write("error: weston's VNC seat cannot be reached: %s\n" % e); sys.stdout.flush(); return 3
    run(vnc, sys.stdin, sys.stdout)
    return 0

if __name__ == "__main__":
    sys.exit(main())
