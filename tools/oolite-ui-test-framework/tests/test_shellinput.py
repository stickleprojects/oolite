"""stages/bin/uitest-shellinput (#45): keys and the mouse for GNOME Shell, through Eval. No GNOME here: gdbus is faked; what the
JavaScript does inside GNOME Shell 50 was checked in the Ubuntu 26.04 stages image (LESSONS.md)."""
import importlib.machinery
import importlib.util
import io
import os
import subprocess
import types

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
PATH = os.path.join(HERE, "..", "stages", "bin", "uitest-shellinput")
loader = importlib.machinery.SourceFileLoader("shellinput", PATH)
spec = importlib.util.spec_from_loader("shellinput", loader)
si = importlib.util.module_from_spec(spec)
loader.exec_module(si)


def fake_gdbus(reply="(true, 'ok')", code=0, err=""):
    calls = []
    def run(cmd, **kw):
        calls.append(cmd)
        return types.SimpleNamespace(returncode=code, stdout=reply, stderr=err)
    return run, calls


def test_keys_are_evdev_codes_on_the_virtual_keyboard():
    assert si.js_for("press 88\n").endswith("global._uitestKbd.notify_key(0, 88, 1);")
    assert si.js_for("release 88").endswith("global._uitestKbd.notify_key(0, 88, 0);")


def test_buttons_become_clutter_numbers():
    """mutter wants 1/2/3 and adds the evdev offset itself: BTN_LEFT given as is became 0x21b, which it rejected."""
    assert si.js_for("down 0x110").endswith("notify_button(0, 1, 1);")
    assert si.js_for("up 272").endswith("notify_button(0, 1, 0);")
    assert si.js_for("down 0x111").endswith("notify_button(0, 3, 1);")
    with pytest.raises(ValueError, match="unknown button"): si.js_for("down 999")


def test_move_is_absolute_and_devices_are_made_once():
    js = si.js_for("move 300 200")
    assert js.endswith("notify_absolute_motion(0, 300, 200);") and js.startswith("if (!global._uitestKbd)")


@pytest.mark.parametrize("line", ["", "bogus", "press", "press F12", "move 1"])
def test_bad_commands_say_what_is_accepted(line):
    with pytest.raises(ValueError):
        si.js_for(line)


def test_main_answers_ok_or_error_per_line_and_drops_the_devices():
    run, calls = fake_gdbus()
    out = io.StringIO()
    slept = []
    assert si.main(stdin=io.StringIO("press 88\nbogus\nrelease 88\n"), stdout=out, run=run, sleep=slept.append) == 0
    assert out.getvalue().splitlines()[0] == "ok" and out.getvalue().splitlines()[1].startswith("error: ") and out.getvalue().splitlines()[2] == "ok"
    # the devices are made first and given time to settle (the first key was lost otherwise), then two commands, then dropped
    assert len(calls) == 4 and calls[0][-1].startswith(si.DEVICES) and slept == [si.SETTLE] and si.DROP in calls[-1][-1]


def test_the_new_pointer_is_moved_to_the_middle_of_the_screen_first():
    """It starts at (0, 0), GNOME's hot corner, which opened the overview and took the game's focus (LESSONS.md)."""
    run, calls = fake_gdbus()
    si.main(stdin=io.StringIO(""), stdout=io.StringIO(), run=run, sleep=lambda s: None)
    assert calls[0][-1].startswith(si.DEVICES + si.CENTRE)
    assert "notify_absolute_motion(0, global.stage.width / 2, global.stage.height / 2)" in si.CENTRE


def test_a_javascript_error_is_reported_not_ok():
    run, _ = fake_gdbus(reply="(false, 'TypeError: x is undefined')")
    out = io.StringIO()
    si.main(stdin=io.StringIO("press 88\n"), stdout=out, run=run, sleep=lambda s: None)
    assert out.getvalue().startswith("error: ") and "threw" in out.getvalue()


def test_check_exits_3_with_the_reason_when_the_shell_is_not_reachable():
    run, _ = fake_gdbus(code=1, err="ServiceUnknown")
    err = io.StringIO()
    assert si.check(stderr=err, run=run) == 3 and "ServiceUnknown" in err.getvalue() and "--unsafe-mode" in err.getvalue()
    ok, _ = fake_gdbus()
    assert si.check(run=ok) == 0


def test_the_file_is_executable():
    assert os.access(PATH, os.X_OK)


def test_fakeinput_picks_it_for_keys_shell():
    from oolite_ui_test_framework import fakeinput, registry
    envs, _ = registry.load()
    assert fakeinput.BINARIES["shell"] == "uitest-shellinput"
    assert {n for n, e in envs.items() if e.keys == "shell"} == {"gnome-wayland-native", "gnome-wayland-native-noplugins", "gnome-wayland-x11", "mutter-native"}
    assert not any(envs[n].keys_na for n in ("gnome-wayland-native", "gnome-wayland-native-noplugins", "gnome-wayland-x11", "mutter-native"))


def test_with_a_log_each_command_is_logged_with_what_the_shell_sees(tmp_path):
    """UITEST_SHELLINPUT_LOG: focus, pointer and the stage's key-event count after each command, so lost keys show where they were lost."""
    run, calls = fake_gdbus(reply="(true, '{\"focus\":\"Oolite | oolite\"}')")
    log = tmp_path / "si.log"
    si.main(stdin=io.StringIO("press 88\nrelease 88\n"), stdout=io.StringIO(), run=run, sleep=lambda s: None, log=str(log))
    lines = log.read_text().splitlines()
    assert [l.split(" ", 1)[1].split(" -> ")[0] for l in lines] == ["start", "press 88", "release 88"]
    assert all("Oolite | oolite" in l for l in lines) and lines[1].split(" -> ")[1].startswith("ok |")
    assert any(si.HOOK in c[-1] and c[-1].endswith(si.STATE) for c in calls)


def test_without_a_log_nothing_extra_is_asked(monkeypatch):
    monkeypatch.delenv("UITEST_SHELLINPUT_LOG", raising=False)
    run, calls = fake_gdbus()
    si.main(stdin=io.StringIO("press 88\n"), stdout=io.StringIO(), run=run, sleep=lambda s: None)
    assert len(calls) == 3


def test_the_log_says_what_is_under_the_pointer():
    # #128: an actor over the game (GNOME 51's startup cover) or a pointer over another window shows in the log
    assert "under: " + si.UNDER in si.STATE and "get_actor_at_pos(1, px, py)" in si.UNDER and "get_meta_window().get_title()" in si.UNDER
