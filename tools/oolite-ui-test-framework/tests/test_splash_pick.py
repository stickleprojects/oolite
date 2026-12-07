"""stages/desktops/gnome/wayland/splash_pick.py (#94): which of the game's windows was the splash, from observe.sh's samples."""
import json
import os
import subprocess
import sys

import importlib.util

HERE = os.path.dirname(os.path.abspath(__file__))
PICK = os.path.join(HERE, "..", "stages", "desktops", "gnome", "wayland", "splash_pick.py")
spec = importlib.util.spec_from_file_location("splash_pick", PICK)
sp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sp)


def win(id, w=768, h=768, title_bar=0):
    return {"id": id, "title": "Oolite", "frame": [0, 0, w, h], "title_bar": title_bar}


def sample(*wins, game=True):
    return json.dumps({"screen": [1920, 1080], "game": game, "windows": list(wins)})


def test_the_first_window_is_the_splash_once_the_game_window_replaces_it():
    lines = [sample(win(7, 0, 0)), sample(win(7, title_bar=36)), sample(win(7, title_bar=40)), sample(win(7), win(9, 1280, 760)),
             sample(win(9, 1280, 760))]
    splash, replaced = sp.pick(lines)
    assert replaced and splash["id"] == 7 and splash["title_bar"] == 0      # its last sample with a size


def test_no_second_window_means_no_splash():
    assert sp.pick([sample(win(7)), sample(win(7))]) == (None, False)
    assert sp.pick([]) == (None, False)


def test_unsized_noise_and_non_game_samples_are_skipped():
    lines = ["stage observe: ...", "{broken", "[1]", sample(win(3, 0, 0)), sample(win(1), game=False), sample({"frame": [0, 0, 5, 5]}),
             sample(win(5, title_bar=36)), sample(win(6, 1280, 760))]
    splash, replaced = sp.pick(lines)
    assert replaced and splash["id"] == 5 and splash["title_bar"] == 36


def test_script_prints_json_and_exits_by_whether_the_splash_was_replaced():
    run = lambda text: subprocess.run([sys.executable, PICK], input=text, capture_output=True, text=True)
    done = run(sample(win(1, title_bar=36)) + "\n" + sample(win(2, 1280, 760)) + "\n")
    assert done.returncode == 0 and json.loads(done.stdout)["title_bar"] == 36
    waiting = run(sample(win(1)) + "\n")
    assert waiting.returncode == 1 and waiting.stdout.strip() == "null"
