"""preconditions: each check's verdict and reason, with fakes (no compositor or X server needed)."""
import subprocess
import types

import pytest

from oolite_ui_test_framework import preconditions as pre


def env(**kw):
    d = dict(name="kwin-xwayland", kind="wayland", session="XWayland", keys="fakeinput", keys_na=False, headed=False, devices=[])
    d.update(kw); return types.SimpleNamespace(**d)


def test_require_fails_as_a_named_precondition():
    pre.require("x", None)
    with pytest.raises(pytest.fail.Exception, match=r"^PRECONDITION input_tool: missing"):
        pre.require("input_tool", "missing")
    with pytest.raises(pre.PreconditionFailed, match="PRECONDITION point_on_screen: off"):
        pre.check("point_on_screen", "off")


def test_input_tool_names_the_tool_this_environment_needs():
    assert pre.input_tool(env(), which=lambda t: "/usr/local/bin/" + t) is None
    assert "uitest-fakeinput is not installed" in pre.input_tool(env(), which=lambda t: None)
    assert "xdotool is not installed" in pre.input_tool(env(keys="xtest"), which=lambda t: None)
    assert pre.input_tool(env(keys_na=True), which=lambda t: None) is None          # no input by design: NOT MEASURABLE, not this
    assert "uitest-wlrinput is not installed" in pre.input_tool(env(keys="virtual"), which=lambda t: None)   # sway native (#44)


def test_fake_input_offered_reports_the_missing_global_and_the_fix():
    done = lambda rc, err="": (lambda *a, **kw: subprocess.CompletedProcess(a, rc, "", err))
    assert pre.fake_input_offered(env(), run=done(0)) is None
    why = pre.fake_input_offered(env(), run=done(3, "no org_kde_kwin_fake_input global\n"))
    assert "no org_kde_kwin_fake_input global" in why and "KWIN_WAYLAND_NO_PERMISSION_CHECKS=1" in why
    assert pre.fake_input_offered(env(keys="xtest"), run=done(3)) is None
    # keys = vnc: asks the session's running injector, never starts a second VNC client (its seat going away takes weston down, #53)
    never = lambda *a, **kw: pytest.fail("ran a second injector")
    pings = []
    assert pre.fake_input_offered(env(keys="vnc"), run=never, ping=pings.append) is None and pings == ["ping"]
    def down(cmd): raise RuntimeError("uitest-vncinput: 'ping' -> \"error: weston's VNC seat cannot be reached: [Errno 111]\"")
    why = pre.fake_input_offered(env(keys="vnc"), run=never, ping=down)
    assert "VNC seat cannot be reached" in why and "--backend=vnc" in why


def session(on=None, grab=True, kind="x11"):
    b = types.SimpleNamespace(autorepeat_on=lambda: on)
    if grab: b.grab = lambda w: None
    return types.SimpleNamespace(backend=b, env=env(kind=kind))


def test_key_repeat_off():
    assert pre.key_repeat_off(session(on=False)) is None
    assert "key repeat is on" in pre.key_repeat_off(session(on=True))
    assert pre.key_repeat_off(session(on=None)) is None                                # cannot tell: no verdict
    assert pre.key_repeat_off(types.SimpleNamespace(backend=None, env=env())) is None  # native Wayland: no X


def test_key_repeat_off_on_native_wayland_reads_the_advertised_rate():
    native = lambda **kw: types.SimpleNamespace(backend=None, env=env(name="kwin-native", session="Wayland native", **kw))
    info = lambda out, code=0: (lambda *a, **k: types.SimpleNamespace(returncode=code, stdout=out))
    on = "\tcapabilities: keyboard\n\tkeyboard repeat rate: 25\n\tkeyboard repeat delay: 600\n"
    assert "advertises key repeat (25/s)" in pre.key_repeat_off(native(), run=info(on))
    assert pre.key_repeat_off(native(), run=info("\tcapabilities: keyboard\n")) is None          # KeyRepeat=nothing: no rate sent
    assert pre.key_repeat_off(native(), run=info("\tkeyboard repeat rate: 0\n")) is None
    assert pre.key_repeat_off(native(), run=info(on, code=1)) is None                              # cannot tell: no verdict
    assert pre.key_repeat_off(native(keys="xtest"), run=info(on)) is None                          # keys cannot reach the game anyway


def test_key_repeat_off_on_weston_connects_the_seat_then_reads_it():
    """keys = vnc (#53): weston's VNC seat has a keyboard only while the injector is connected, so it is connected first; and here a
    missing repeat line fails, since it would mean no keyboard rather than repeat off."""
    weston = lambda: types.SimpleNamespace(backend=None, env=env(name="weston-native", session="Wayland native", keys="vnc"))
    info = lambda out, code=0: (lambda *a, **k: types.SimpleNamespace(returncode=code, stdout=out))
    pings = []
    seat = "\tname: VNC Client\n\tcapabilities: pointer keyboard\n"
    off = seat + "\tkeyboard repeat delay: 400\n"   # weston with repeat-rate=0: wayland-info prints no rate line at all
    assert pre.key_repeat_off(weston(), run=info(off), ping=pings.append) is None and pings == ["ping"]
    on = seat + "\tkeyboard repeat rate: 40\n\tkeyboard repeat delay: 400\n"
    assert "advertises key repeat (40/s)" in pre.key_repeat_off(weston(), run=info(on), ping=pings.append)
    assert "repeat-rate=0" in pre.key_repeat_off(weston(), run=info(on), ping=pings.append)
    assert "VNC seat is not connected" in pre.key_repeat_off(weston(), run=info("interface: 'wl_compositor'\n"), ping=pings.append)
    def down(cmd): raise RuntimeError("uitest-vncinput: 'ping' -> 'exited'")
    assert "cannot connect the VNC injector" in pre.key_repeat_off(weston(), run=info(""), ping=down)
    def missing(*a, **k): raise FileNotFoundError("wayland-info")
    assert "cannot run wayland-info" in pre.key_repeat_off(weston(), run=missing, ping=pings.append)


def test_key_repeat_off_on_gnome_reads_gnomes_own_setting():
    """GNOME stages (keys = shell): the gsettings key, native and XWayland alike; a setting that cannot be read fails (#45)."""
    gnome = lambda backend=None: types.SimpleNamespace(backend=backend, env=env(name="mutter-native", session="Wayland native", keys="shell"))
    calls = []
    def gs(out, code=0, err=""):
        def run(cmd, **kw): calls.append(cmd); return types.SimpleNamespace(returncode=code, stdout=out, stderr=err)
        return run
    assert pre.key_repeat_off(gnome(), run=gs("false\n")) is None
    assert calls[-1] == ["gsettings", "get", "org.gnome.desktop.peripherals.keyboard", "repeat"]
    assert "GNOME's key repeat is on" in pre.key_repeat_off(gnome(), run=gs("true\n"))
    assert "cannot read" in pre.key_repeat_off(gnome(), run=gs("", 1, "Cannot autolaunch D-Bus"))
    assert "Cannot autolaunch D-Bus" in pre.key_repeat_off(gnome(), run=gs("", 1, "Cannot autolaunch D-Bus"))
    def missing(cmd, **kw): raise FileNotFoundError("gsettings")
    assert "is gsettings installed" in pre.key_repeat_off(gnome(), run=missing)
    # gnome-wayland-x11 has an X backend, but the repeat that reaches the game is still GNOME's
    assert "GNOME's key repeat is on" in pre.key_repeat_off(gnome(types.SimpleNamespace(autorepeat_on=lambda: False)), run=gs("true"))


def test_screenshot_support_only_where_an_x_session_should_grab():
    assert pre.screenshot_support(session()) is None
    assert "python-xlib missing" in pre.screenshot_support(session(grab=False))
    assert pre.screenshot_support(types.SimpleNamespace(backend=None, env=env())) is None


def test_render_device_for_headed_and_declared_devices():
    assert pre.render_device(env(), exists=lambda p: False) is None
    assert "/dev/dri is missing" in pre.render_device(env(headed=True), exists=lambda p: False)
    assert "modprobe udmabuf" in pre.render_device(env(devices=["/dev/udmabuf"]), exists=lambda p: False)
    assert pre.render_device(env(devices=["/dev/udmabuf"]), exists=lambda p: True) is None


def test_requested_window_comes_from_the_game_log():
    log = ("21:54:46 [display.initGL]: Requested a new surface of 1280 x 720, windowed.\n"
           "21:54:50 [display.initGL]: Requested a new surface of 1024 x 768, fullscreen.\n")
    assert pre.requested_window(log) == (1280, 720)
    assert pre.requested_window("nothing") is None


def test_window_fits_screen():
    assert pre.window_fits_screen((1280, 720), (0, 0, 1920, 1080)) is None
    why = pre.window_fits_screen((1280, 720), (0, 0, 1024, 768))
    assert "1280x720 window but the screen is 1024x768" in why
    assert pre.window_fits_screen(None, (0, 0, 1024, 768)) is None


def test_window_size_as_requested():
    assert pre.window_size_as_requested((1280, 720), (1280, 720)) is None
    assert pre.window_size_as_requested((1280, 720), (1281, 719)) is None
    assert "1280x720 window but the window manager made it 3836x1053" in pre.window_size_as_requested((1280, 720), (3836, 1053))
    assert pre.window_size_as_requested(None, (3836, 1053)) is None and pre.window_size_as_requested((1280, 720), None) is None


def test_point_on_screen():
    assert pre.point_on_screen(642, 681, (0, 0, 1280, 720)) is None
    assert "off the 1280x720 screen" in pre.point_on_screen(642, 740, (0, 0, 1280, 720))
    assert pre.point_on_screen(1100, 10, (1024, 0, 1024, 768)) is None                # second head


def test_window_size_for_fits_the_screen_or_is_deliberately_larger():
    from oolite_ui_test_framework import scenarios as sc
    assert sc.window_size_for((0, 0, 1920, 1080)) == (1280, 720)
    assert sc.window_size_for((0, 0, 1024, 768)) == (800, 600)                        # 1280x720 does not fit
    assert sc.window_size_for((0, 0, 1280, 720)) == (800, 600)                        # fits only without a frame
    assert sc.window_size_for((1024, 0, 1024, 768), oversize=True) == (1280, 1024)
    assert sc.window_size_for(None) == (1280, 720)


def test_set_window_size_rewrites_the_saved_size_and_keeps_the_rest(tmp_path):
    from oolite_ui_test_framework import scenarios as sc
    gd = tmp_path / "GameData"; gd.mkdir()
    (gd / "oolite.plist").write_text('{\n    fullscreen = 0;\n    "volume_control" = "0.5";\n    "window_height" = 720;\n    "window_width" = 1280;\n}')
    sc.set_window_size(str(tmp_path), (800, 600))
    t = (gd / "oolite.plist").read_text()
    assert '"window_width" = 800;' in t and '"window_height" = 600;' in t and "fullscreen = 0;" in t and "1280" not in t
    fresh = tmp_path / "fresh"; fresh.mkdir()
    sc.set_window_size(str(fresh), (800, 600))                                          # no plist yet: one is written
    t = (fresh / "GameData" / "oolite.plist").read_text()
    assert t.strip().startswith("{") and t.strip().endswith("}") and '"window_width" = 800;' in t


def test_the_wlroots_injector_is_checked_like_fake_input_without_the_kwin_hint():
    done = lambda rc, err="": (lambda *a, **kw: subprocess.CompletedProcess(a, rc, "", err))
    why = pre.fake_input_offered(env(keys="virtual"), run=done(3, "missing zwp_virtual_keyboard_manager_v1"))
    assert why == "missing zwp_virtual_keyboard_manager_v1"
    assert pre.fake_input_offered(env(keys="xtest"), run=done(3)) is None


def test_pointer_reaches_game():
    f = pre.pointer_reaches_game
    assert f(True, False, (642, 645), (640, 360)) is None        # the crosshair followed the pointer
    assert f(False, False, (642, 645), (640, 360)) is None       # no crosshair anywhere: nothing to judge by
    assert f(True, True, (650, 370), (640, 360)) is None         # both: the point is at the centre
    assert f(False, True, (650, 370), (640, 360)) is None        # too close to the centre to tell
    why = f(False, True, (642, 645), (640, 360))
    assert "stayed at the window centre (640, 360)" in why and "(642, 645)" in why and "#128" in why
