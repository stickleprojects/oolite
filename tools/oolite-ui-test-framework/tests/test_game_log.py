"""game_log: reading the game's own logs from its run folder."""
from oolite_ui_test_framework import game_log


def test_keydowns_counts_all_or_one_key_and_none_without_a_log(tmp_path):
    (tmp_path / "Logs").mkdir()
    (tmp_path / "Logs" / "Latest.log").write_text("a: Keydown scancode = 69, unicode = 327\nb: Keydown scancode = 81, unicode = 269\n"
                                                  "c: Keyup scancode = 81, unicode = 269\n")
    (tmp_path / "out.log").write_text("printed\n")
    g = type("G", (), {"dir": str(tmp_path)})()
    assert game_log.keydowns(g) == 2 and game_log.keydowns(g, "F12") == 1 and game_log.keydowns(g, "Down") == 1
    assert [n for n, _ in game_log.texts(g, ("out.log", "Latest.log"))].count("out.log") == 1
    assert game_log.keydowns(object()) is None and game_log.texts(object()) == []


MOTION = "INFO: SDL EVENT: SDL_EVENT_MOUSE_MOTION (timestamp=%d windowid=2 which=0 state=0 x=%s y=%s xrel=-1 yrel=0)\n"


def test_sdl_motion_since_counts_the_motion_sdl_logged_after_the_mark(tmp_path):
    """SDL3's own event log (SDL_EVENT_LOGGING=2) says whether SDL in the game got a click's pointer motion, and where (#128)."""
    g = type("G", (), {"dir": str(tmp_path)})(); out = tmp_path / "out.log"
    out.write_text("INFO: SDL EVENT: SDL_EVENT_WINDOW_SHOWN (timestamp=1 windowid=2 data1=0 data2=0)\n" + MOTION % (2, "10", "10"))
    mark = game_log.out_log_size(g)
    assert game_log.sdl_motion_since(g, mark) == "SDL in the game got no mouse motion"
    with open(out, "a") as f: f.write(MOTION % (3, "641", "645") + "other output\n" + MOTION % (4, "640", "645"))
    assert game_log.sdl_motion_since(g, mark) == "SDL in the game got 2 mouse motion events, the last at (640, 645)"
    assert game_log.sdl_motion_since(g, 0).startswith("SDL in the game got 3 mouse motion events")


def test_no_sdl_event_log_is_not_read_as_no_motion(tmp_path):
    g = type("G", (), {"dir": str(tmp_path)})()
    assert game_log.out_log_size(g) is None and game_log.sdl_motion_since(g, None) == ""
    (tmp_path / "out.log").write_text("the game printed this, and SDL logged no events (SDL_EVENT_LOGGING not set)\n")
    assert game_log.sdl_motion_since(g, 0) == ""
    assert game_log.out_log_size(object()) is None
