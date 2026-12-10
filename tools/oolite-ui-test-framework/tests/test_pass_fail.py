"""pass_fail: the (outcome, reason) a game test gets from a launch record. Records are plain dicts written by hand, as the plugin
would record them; old records with missing fields must give skipped or passed, never failed."""
from oolite_ui_test_framework import pass_fail




def test_saved_size():
    w = (1280, 720); c = pass_fail.check_saved_size
    assert c({"client": "1280x720+0+30", "outer": "1296x784+0+0"}, w)[0] == pass_fail.PASSED
    assert c({"client": "800x600+0+30"}, w) == (pass_fail.FAILED, "client area 800x600, saved size 1280x720")
    assert c({"outer": "1290x750+0+0"}, w)[0] == pass_fail.PASSED and c({"outer": "1920x1080+0+0"}, w)[0] == pass_fail.FAILED
    assert c({"requested_w": 800, "requested_h": 600, "client": "800x600+0+0"}, w) == (pass_fail.FAILED, "the game asked for 800x600, not the saved 1280x720")
    assert c({"outer": "NA"}, w)[0] == pass_fail.SKIPPED and c({"exited": 1}, w)[0] == pass_fail.FAILED


def test_f12_failure_says_how_it_was_judged_and_a_round_trip_must_end_windowed():
    from oolite_ui_test_framework.pass_fail import FAILED, PASSED
    assert pass_fail.check_f12_toggle({"t_ok": 0, "t_method": "key", "t_judged_by": "state"}) == (FAILED, "F12 did not put the window in full-screen state (key)")
    assert pass_fail.check_f12_toggle({"t_ok": 0, "t_method": "key"})[1] == "F12 did not change the window size (key)"
    assert pass_fail.check_f12_toggle({"t_ok": 1, "t_fs_after": 1}) == (FAILED, "the window was still full screen after the second F12")
    assert pass_fail.check_f12_toggle({"t_ok": 1, "t_fs_after": 0, "t_frame": 1, "t_focus": 1, "t_centred": 1})[0] == PASSED


def test_f12_round_trip_does_not_need_centring_where_placement_is_random():
    """weston-native maps the window again after full screen at a new random place (#53); frame, focus and leaving full screen count."""
    from oolite_ui_test_framework.pass_fail import FAILED, PASSED
    off = {"t_ok": 1, "t_fs_after": 0, "t_frame": 1, "t_focus": 1, "t_centred": 0}
    assert pass_fail.check_f12_toggle(off) == (FAILED, "after the round trip the window lost: centred")
    assert pass_fail.check_f12_toggle(off, random_placement=True) == (PASSED, "")
    assert pass_fail.check_f12_toggle(dict(off, t_focus=0), random_placement=True) == (FAILED, "after the round trip the window lost: focus")
    assert pass_fail.check_f12_toggle(dict(off, t_fs_after=1), random_placement=True)[0] == FAILED


def test_splash_has_no_title_bar():
    from oolite_ui_test_framework.pass_fail import check_splash_has_no_title_bar, PASSED, FAILED, SKIPPED
    assert check_splash_has_no_title_bar({"splash_frame": 0}) == (PASSED, "")
    assert check_splash_has_no_title_bar({"splash_frame": "1"})[0] == FAILED
    assert check_splash_has_no_title_bar({"splash_frame": 1, "exited": 1})[0] == FAILED
    # #143: a NOT MEASURABLE says which window sizes the sampler saw
    why = check_splash_has_no_title_bar({"startup_sizes": "1280x720@2500"})
    assert why[0] == SKIPPED and why[1].endswith("; window sizes seen (WxH@ms): 1280x720@2500")
    assert check_splash_has_no_title_bar({})[1].endswith("no probe here sees its title bar")   # data from before #143
    assert check_splash_has_no_title_bar({"splash_frame": "NA", "exited": "1"}) == (FAILED, "the game window was gone (game exited)")
    o, why = check_splash_has_no_title_bar({"splash_frame": None})
    assert o == SKIPPED and why.startswith("NOT MEASURABLE")


def test_apply_outcomes_turns_a_not_applicable_skip_into_na():
    """A centring test skipped as NOT APPLICABLE (weston places windows at random) must not count as off centre in the report."""
    rec = {"centred": 0, "splash_centred": 0, "frame": 1}
    out = pass_fail.apply_outcomes(rec, {"test_game_window_centred": (pass_fail.SKIPPED, "NOT APPLICABLE"),
                                         "test_splash_centred": (pass_fail.SKIPPED, "NOT APPLICABLE"), "test_has_frame": (pass_fail.PASSED, "")})
    assert out["centred"] is None and out["splash_centred"] is None and out["frame"] == 1


def test_weston_native_places_windows_at_random():
    from oolite_ui_test_framework import registry
    envs, _ = registry.load()
    assert envs["weston-native"].random_placement and not envs["weston-xwayland"].random_placement and not envs["marco"].random_placement


def test_a_not_measurable_splash_says_which_game_windows_the_x_server_mapped():
    # #143: the X server's own record of the game's windows shows whether a splash was there to see
    from oolite_ui_test_framework.pass_fail import check_splash_has_no_title_bar, SKIPPED
    o, why = check_splash_has_no_title_bar({"startup_sizes": "1280x757@1130", "startup_x_windows": "768x768@640,1280x720@1020"})
    assert o == SKIPPED and why.endswith("window sizes seen (WxH@ms): 1280x757@1130; game windows the X server mapped (WxH@ms): 768x768@640,1280x720@1020")
