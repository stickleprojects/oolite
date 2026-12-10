"""Scenarios against a scripted fake session and a fake clock: no display, no game."""
import pytest

from oolite_ui_test_framework import geometry, raw_results, registry, scenarios
from oolite_ui_test_framework.probes import common


class FakeClock:
    def __init__(self): self.t = 0.0
    def monotonic(self): return self.t
    def sleep(self, s): self.t += s


class FakeSession:
    """observe() returns the scripted Obs for the current fake time."""
    def __init__(self, clock, script, present=True, toggle_sizes=None):
        self.clock = clock; self.script = script; self.present = present; self.primary = (0, 0, 3840, 1080); self.backend = object(); self.keys = []
        self.env = registry.Environment(name="fake", family="fake", session="X11", image="arch", kind="x11", start=["x"])
    def observe(self, cheap_only=False):
        o = None
        for t, ob in self.script:
            if self.clock.t >= t: o = ob
        return o
    def window_present(self, game): return self.present
    def window_id(self): return 7
    def send_key(self, key, window=None):
        self.keys.append((key, window))
        if self.toggle: self.script.append((self.clock.t, self.toggle.pop(0)))
    def key_down(self, key): self.send_key(key)
    def key_up(self, key): pass
    toggle = None


def norm(rec):
    return {k: raw_results.fmt(v) for k, v in rec.items()}


def splash(): return common.Obs(framed=0, focused=0, outer=(1536, 156, 768, 768))


def game(): return object()


def test_startup_samples_splash_post_end():
    clk = FakeClock()
    final = common.Obs(framed=1, focused=1, outer=(1280, 180, 1280, 720), client=(1281, 200, 1280, 700), source="x11")
    s = FakeSession(clk, [(0.0, None), (1.0, splash()), (4.0, common.Obs(framed=1, focused=1, outer=(1270, 170, 1300, 740))), (7.0, final)])
    rec = scenarios.run_startup(s, game(), scenarios.Opts(), clk)
    assert rec["outer"] == "1280x720+1280+180" and rec["splash_outer"] == "768x768+1536+156"
    assert rec["post_outer"] == "1300x740+1270+170"        # first sample >= 2 s after the first size change (at 4.0)
    full = geometry.apply(dict(rec, wm="m", build="b", screen="s", run=1))
    assert full["dx"] == "0" and full["centred"] == "1" and full["splash_dx"] == "0"
    assert 10 <= clk.t < 11                                 # settled: unchanged for 3 s after the last change (at 7.0), not the 14 s cap


def test_startup_samples_the_full_wait_without_settling():
    """--ui-settle 0, a window that keeps changing, or one whose size never changes (no post sample): sample for the whole 14 s."""
    final = common.Obs(framed=1, focused=1, outer=(1280, 180, 1280, 720))
    moving = [(t * 0.5, common.Obs(framed=1, focused=1, outer=(1280 + int(t), 180, 1280, 720))) for t in range(1, 28)]
    for settle, script in ((0, [(1.0, splash()), (4.0, final)]), (3.0, [(1.0, splash()), (2.0, final)] + moving), (3.0, [(1.0, splash())])):
        clk = FakeClock(); s = FakeSession(clk, script)
        scenarios.run_startup(s, game(), scenarios.Opts(settle=settle), clk)
        assert clk.t >= 14


def test_exited_run_fails_all_and_has_no_geometry():
    clk = FakeClock(); s = FakeSession(clk, [], present=False)
    rec = scenarios.record(s, game(), "marco", "base", "3840x1080", 3, scenarios.Opts(), clk)
    r = norm(rec)
    assert (r["frame"], r["focus"], r["centred"], r["exited"]) == ("0", "0", "0", "1") and r["dx"] == "NA"


def test_unmeasurable_fields_are_na_not_failures():
    clk = FakeClock(); s = FakeSession(clk, [(0, common.Obs())])
    rec = scenarios.record(s, game(), "mutter-native", "base", "3840x1080", 1, scenarios.Opts(), clk)
    r = norm(rec)
    assert r["frame"] == "NA" and r["focus"] == "NA" and r["centred"] == "NA" and r["dx"] == "NA" and r["exited"] == "0"


def test_toggle_round_trip_ok():
    clk = FakeClock(); win = common.Obs(framed=1, focused=1, outer=(1280, 180, 1280, 720))
    s = FakeSession(clk, [(0, win)]); s.toggle = [common.Obs(framed=0, focused=1, outer=(0, 0, 3840, 1080)), win]
    t = scenarios.run_toggle(s, game(), scenarios.Opts(toggle=True), clk)
    assert t["t_ok"] == 1 and t["t_method"] == "key" and t["t_outer"] == "1280x720+1280+180" and [k for k, _ in s.keys] == ["F12", "F12"]


def test_toggle_of_a_maximised_window_is_judged_on_the_client_area():
    """#10: a maximised window's frame already covers the 1024x768 screen; fullscreen only drops the title bar, so only the client grows.
    Judged on the frame, the first F12 looked ignored and the sendevent fallback toggled the game back."""
    clk = FakeClock()
    maxed = common.Obs(framed=1, focused=1, outer=(0, 0, 1024, 768), client=(0, 37, 1024, 731))
    full = common.Obs(framed=0, focused=1, outer=(0, 0, 1024, 768), client=(0, 0, 1024, 768))
    s = FakeSession(clk, [(0, maxed)]); s.primary = (0, 0, 1024, 768); s.toggle = [full, maxed]
    t = scenarios.run_toggle(s, game(), scenarios.Opts(toggle=True), clk)
    assert t["t_ok"] == 1 and t["t_method"] == "key" and [k for k, _ in s.keys] == ["F12", "F12"]


def test_toggle_ignored_falls_back_then_fails():
    clk = FakeClock(); win = common.Obs(framed=0, focused=0, outer=(0, 0, 768, 768))
    s = FakeSession(clk, [(0, win)]); s.toggle = []
    t = scenarios.run_toggle(s, game(), scenarios.Opts(toggle=True), clk)
    assert t["t_ok"] == 0 and t["t_method"] == "sendevent" and s.keys == [("F12", None), ("F12", 7)] and t["t_centred"] == 0


def test_timing_constants_match_trial_sh():
    o = scenarios.Opts()
    assert (o.wait, o.sample, o.post_delay, o.tol) == (14.0, 0.5, 2.0, 40)


def test_game_log_is_kept_before_the_run_folder_is_deleted(tmp_path):
    run = tmp_path / "uitest-run.x"; (run / "GameData" / ".logs").mkdir(parents=True)
    (run / "GameData" / ".logs" / "Latest.log").write_text("Keydown scancode = 69, unicode = 327\n")
    g = scenarios.Game("/nonexistent.AppImage", keep_log=str(tmp_path / "logs" / "kwin-run1-fresh.log")); g.dir = str(run)
    g.stop(sleep=lambda s: None)
    assert not run.exists()
    assert "scancode = 69" in (tmp_path / "logs" / "kwin-run1-fresh.log").read_text()


def test_stop_waits_only_until_the_game_has_gone(monkeypatch):
    """No fixed 2 s sleep: polling stops once the game has exited, and gives up at the cap if it never does."""
    for left, want in ((3, 3), (None, 20)):
        g = scenarios.Game("/nonexistent.AppImage"); naps = []
        monkeypatch.setattr(g, "alive", lambda: left is None or len(naps) < left)
        g.stop(sleep=naps.append)
        assert len(naps) == want and all(n == 0.1 for n in naps)


def test_stop_also_waits_for_the_appimage_runtime(monkeypatch):
    """The game has gone but our child (the AppImage runtime) is still deleting its extracted copy: keep waiting for it."""
    import types
    g = scenarios.Game("/nonexistent.AppImage"); naps = []
    g.proc = types.SimpleNamespace(poll=lambda: 0 if len(naps) >= 5 else None)
    monkeypatch.setattr(g, "alive", lambda: False)
    g.stop(sleep=naps.append)
    assert len(naps) == 5


def test_toggle_takes_frame_from_a_full_observation_and_shoots_each_stage():
    """On XWayland only the (not cheap) compositor probe sees the frame: the after-toggle frame must not come from the cheap probes alone."""
    clk = FakeClock(); win = common.Obs(framed=0, focused=1, outer=(1280, 180, 1280, 720))
    s = FakeSession(clk, [(0, win)]); s.toggle = [common.Obs(framed=0, focused=1, outer=(0, 0, 3840, 1080)), win]
    full = s.observe; calls = []
    s.observe = lambda cheap_only=False: (full() if cheap_only else common.Obs(framed=1, focused=1, outer=win.outer))
    t = scenarios.run_toggle(s, game(), scenarios.Opts(toggle=True), clk, shoot=calls.append)
    assert t["t_frame"] == 1 and calls == ["before", "fullscreen", "after"]


def test_key_logging_is_added_to_the_run_folder_but_never_overwrites(tmp_path):
    scenarios.add_key_logging(str(tmp_path))
    p = tmp_path / "GameData" / "AddOns" / "logcontrol.plist"
    assert "input.keyMapping.keyPress = yes" in p.read_text()
    p.write_text("mine"); scenarios.add_key_logging(str(tmp_path))
    assert p.read_text() == "mine"


def test_toggle_is_judged_by_full_screen_state_when_the_size_cannot_change():
    """#42: KWin 5.27 X11 fits a window larger than the screen by making its client area the screen size, so windowed and full screen are
    the same size. Judged by size, F12 looked ignored and the fallback F12 undid it; by the window manager's state it works."""
    clk = FakeClock(); size = dict(outer=(0, 0, 3840, 1080), client=(0, 0, 3840, 1080))
    windowed = common.Obs(framed=1, focused=1, fullscreen=0, **size); full = common.Obs(framed=0, focused=1, fullscreen=1, **size)
    s = FakeSession(clk, [(0, windowed)]); s.toggle = [full, windowed]
    t = scenarios.run_toggle(s, game(), scenarios.Opts(toggle=True), clk)
    assert t["t_ok"] == 1 and t["t_method"] == "key" and t["t_judged_by"] == "state" and [k for k, _ in s.keys] == ["F12", "F12"]
    assert (t["t_fs_before"], t["t_fs_during"], t["t_fs_after"]) == (0, 1, 0)


def test_no_fallback_f12_when_the_game_logged_the_first(monkeypatch):
    """A second F12 after one the game received switches it straight back; only resend when the game never saw the first."""
    clk = FakeClock(); win = common.Obs(framed=1, focused=1, fullscreen=0, outer=(1280, 180, 1280, 720))
    s = FakeSession(clk, [(0, win)]); s.toggle = []
    presses = iter([0, 1]); monkeypatch.setattr(scenarios, "f12_presses", lambda g: next(presses))
    t = scenarios.run_toggle(s, game(), scenarios.Opts(toggle=True), clk)
    assert t["t_ok"] == 0 and t["t_method"] == "key" and s.keys == [("F12", None)]


def test_full_screen_state_comes_from_the_full_observation_where_the_cheap_probes_lack_it():
    clk = FakeClock(); s = FakeSession(clk, [(0, common.Obs(outer=(0, 0, 10, 10)))])
    full = s.observe; s.observe = lambda cheap_only=False: full() if cheap_only else common.Obs(fullscreen=1)
    o = scenarios._toggle_obs(s)
    assert o.outer == (0, 0, 10, 10) and o.fullscreen == 1


def test_f12_presses_counts_scancode_69_in_the_game_log(tmp_path):
    (tmp_path / "Logs").mkdir()
    (tmp_path / "Logs" / "Latest.log").write_text("x [input.keyMapping.keyPress.keyDown]: Keydown scancode = 69, unicode = 327\n"
                                                  "x [input.keyMapping.keyPress.keyDown]: Keydown scancode = 81, unicode = 269\n")
    assert scenarios.f12_presses(type("G", (), {"dir": str(tmp_path)})()) == 1 and scenarios.f12_presses(object()) is None


# ---- the splash frame (#94)
def x11obs(outer, client=None, framed=1):
    return common.Obs(framed=framed, focused=0, outer=outer, client=client or outer, source="x11")


def test_decorated_by_geometry_for_x11_and_by_the_probe_for_compositors():
    assert scenarios.decorated(x11obs((10, 10, 768, 768))) == 0                          # reparented into a frame of the same size
    assert scenarios.decorated(x11obs((10, 0, 768, 794), (10, 22, 768, 768))) == 1      # a title bar above the client, 4 px border below
    assert scenarios.decorated(common.Obs(framed=1, outer=(0, 0, 1, 1), source="x11")) is None   # no client area: cannot tell
    assert scenarios.decorated(common.Obs(framed=1, source="compositor")) == 1               # no client area: the probe's flag
    # KWin's noBorder / sway's border said framed, but the frame was exactly the client area: no decorations
    assert scenarios.decorated(common.Obs(framed=1, outer=(576, 156, 768, 768), client=(576, 156, 768, 768), source="compositor")) == 0
    assert scenarios.decorated(common.Obs(framed=1, outer=(572, 152, 776, 808), client=(576, 188, 768, 768), source="compositor")) == 1
    # weston-xwayland: a borderless window in a frame 32 px larger all round (a drop shadow only), as measured on rel264
    assert scenarios.decorated(x11obs((544, 124, 832, 832), (576, 156, 768, 768))) == 0
    assert scenarios.decorated(common.Obs(framed=None, source="compositor")) is None
    assert scenarios.decorated(None) is None


def startup(script, present=True):
    clk = FakeClock()
    return scenarios.run_startup(FakeSession(clk, script, present=present), game(), scenarios.Opts(), clk)


FINAL = common.Obs(framed=1, focused=1, outer=(1280, 180, 1280, 720), source="compositor")


def test_splash_frame_is_any_decorated_sample_before_the_size_change():
    framed_late = common.Obs(framed=1, focused=0, outer=(1536, 156, 768, 768), source="compositor")
    assert startup([(1.0, splash()), (4.0, FINAL)])["splash_frame"] == 0
    assert startup([(1.0, splash()), (2.0, framed_late), (4.0, FINAL)])["splash_frame"] == 1


def test_splash_frame_is_na_without_a_size_change_or_any_frame_information():
    assert startup([(1.0, FINAL)])["splash_frame"] is None                      # only one size seen: maybe no splash at all
    unknown = common.Obs(focused=0, outer=(1536, 156, 768, 768), source="compositor")
    assert startup([(1.0, unknown), (4.0, FINAL)])["splash_frame"] is None


def test_splash_frame_is_kept_when_the_game_exits():
    rec = startup([(1.0, splash()), (4.0, FINAL)], present=False)
    assert rec["exited"] == 1 and rec["splash_frame"] == 0


def test_libraries_loaded_names_the_decoration_plugin_and_whether_host_gtk_came_in():
    """#98: the C libdecor with the host's GTK plugin loads host GTK into the game; libdecor-rs loads no plugin at all."""
    ext = "/tmp/appimage_extracted_ab12/"
    row = lambda path: "7f00-7f10 r-xp 00000000 08:01 42 %s" % path
    host = "\n".join([row(ext + "lib/libdecor-0.so.0"), row("/usr/lib/x86_64-linux-gnu/libdecor/plugins-1/libdecor-gtk.so"),
                      row("/usr/lib/x86_64-linux-gnu/libgtk-3.so.0.2400.41"), "7f20-7f30 rw-p 00000000 00:00 0"])
    assert scenarios.libraries_loaded(["1"], read=lambda pid: host) == {"decor_plugin": "gtk:host", "host_gtk": 1}
    bundled = "\n".join([row(ext + "lib/libdecor/plugins-1/libdecor-cairo.so"), row(ext + "lib/libgtk-3.so.0")])
    assert scenarios.libraries_loaded(["1"], read=lambda pid: bundled) == {"decor_plugin": "cairo:bundled", "host_gtk": 0}
    assert scenarios.libraries_loaded(["1", "2"], read=lambda pid: row(ext + "lib/libdecor-0.so.0")) == {"decor_plugin": "none", "host_gtk": 0}
    def gone(pid): raise FileNotFoundError(pid)
    assert scenarios.libraries_loaded(["1"], read=gone) == {"decor_plugin": None, "host_gtk": None}
    assert scenarios.libraries_loaded([]) == {"decor_plugin": None, "host_gtk": None}


def test_every_startup_records_what_the_game_loaded_for_decorations(monkeypatch):
    """The pytest plugin calls run_startup, not record: the probe must be in run_startup, or Docker runs never record it (#98)."""
    monkeypatch.setattr(scenarios, "libraries_loaded", lambda: {"decor_plugin": "cairo:bundled", "host_gtk": 0})
    rec = startup([(1.0, splash()), (4.0, FINAL)])
    assert (rec["decor_plugin"], rec["host_gtk"]) == ("cairo:bundled", 0)
    assert "decor_plugin" not in startup([(1.0, splash()), (4.0, FINAL)], present=False)   # no game window: nothing to read


def test_a_probe_that_breaks_records_unknown_and_never_fails_the_run(monkeypatch):
    def boom(): raise RuntimeError("pgrep missing")
    monkeypatch.setattr(scenarios, "libraries_loaded", boom)
    rec = startup([(1.0, splash()), (4.0, FINAL)])
    assert (rec["decor_plugin"], rec["host_gtk"]) == (None, None)


def test_startup_records_each_window_size_seen_and_when():
    # #143: on GNOME XWayland half the runs saw no size change, so the splash was not measured; this says what was seen instead
    rec = startup([(1.0, splash()), (4.0, FINAL)])
    sizes = rec["startup_sizes"].split(",")
    assert [s.split("@")[0] for s in sizes] == ["768x768", "1280x720"]
    assert int(sizes[0].split("@")[1]) < int(sizes[1].split("@")[1])
    assert startup([(1.0, FINAL)])["startup_sizes"].split("@")[0] == "1280x720"   # the game window only: the splash was missed


class FakeMapWatch:
    """xwindows.MapWatch on the fake clock: wait() wakes early at each time in `maps` (the X server mapped a game window)."""
    def __init__(self, clk, maps, windows="768x768@600,1280x720@900"):
        self.clk, self.maps, self.windows_ = clk, list(maps), windows; self.closed = False
    def wait(self, seconds):
        now = self.clk.monotonic(); due = [t for t in self.maps if now < t <= now + seconds]
        if due: self.maps.remove(due[0]); self.clk.sleep(due[0] - now); return True
        self.clk.sleep(seconds); return False
    def windows(self): return self.windows_
    def close(self): self.closed = True


def test_a_splash_shorter_than_the_sample_interval_is_caught_when_the_x_server_maps_it(monkeypatch):
    # #143: from the second launch the splash lasts only as long as the game loads; one shown from 0.6 s to 0.9 s falls between the
    # samples at 0.5 s and 1.0 s, so the size change is never seen. With x_events the sampler looks the moment a game window maps.
    script = [(0.6, splash()), (0.9, FINAL)]
    clk = FakeClock()
    assert scenarios.run_startup(FakeSession(clk, script), game(), scenarios.Opts(), clk)["splash_frame"] is None   # missed
    clk = FakeClock(); w = FakeMapWatch(clk, [0.6, 0.9])
    monkeypatch.setattr(scenarios.xwindows.MapWatch, "start", classmethod(lambda cls: w))
    rec = scenarios.run_startup(FakeSession(clk, script), game(), scenarios.Opts(x_events=True), clk)
    assert rec["splash_frame"] == 0 and rec["startup_sizes"].startswith("768x768@600,1280x720@900")
    assert rec["startup_x_windows"] == "768x768@600,1280x720@900" and w.closed


def test_without_x_events_no_watch_is_started(monkeypatch):
    monkeypatch.setattr(scenarios.xwindows.MapWatch, "start", classmethod(lambda cls: pytest.fail("no watch without x_events")))
    assert startup([(1.0, splash()), (4.0, FINAL)])["startup_x_windows"] is None
