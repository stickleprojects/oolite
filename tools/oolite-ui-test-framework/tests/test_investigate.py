"""The investigate/ scripts (docs/investigating.md, #123), offline: a library swap round-trips through a small AppImage made here
(an ELF runtime, /bin/true, with a squashfs after it), every argument mistake gets a message saying what to do, and text-sha.sh
compares only a library's code. fetch-ci-appimage.sh needs the network, so only its argument checks are here; its run against
OoliteProject/oolite run 48142991063 is the worked example in the guide."""
import os
import shutil
import subprocess

import pytest

HERE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "investigate")
TRUE = shutil.which("true")


def run(script, *args, **kw):
    return subprocess.run([os.path.join(HERE, script)] + [str(a) for a in args], capture_output=True, text=True, **kw)


def offset(path):
    return int(subprocess.run(["bash", "-c", '. "$1"; appimage_offset "$2"', "-", os.path.join(HERE, "lib.sh"), str(path)],
                              capture_output=True, text=True, check=True).stdout)


@pytest.fixture
def appimage(tmp_path):
    """A minimal type 2 AppImage: /bin/true as the runtime, then a squashfs with lib/libdemo.so.0, a link to it, and AppRun."""
    root = tmp_path / "root"; (root / "lib").mkdir(parents=True)
    (root / "lib" / "libdemo.so.0").write_bytes(b"old library\n"); os.chmod(root / "lib" / "libdemo.so.0", 0o755)
    os.symlink("libdemo.so.0", root / "lib" / "libdemo.so")
    (root / "AppRun").write_text("#!/bin/sh\n")
    subprocess.run(["mksquashfs", str(root), str(tmp_path / "fs"), "-root-owned", "-noappend", "-comp", "gzip", "-quiet"], check=True,
                   capture_output=True)
    app = tmp_path / "in" / "Demo-1.0-x86_64.AppImage"; app.parent.mkdir()
    app.write_bytes(open(TRUE, "rb").read() + (tmp_path / "fs").read_bytes())
    return app


def read_back(app, path, tmp_path):
    tmp_path.mkdir(parents=True, exist_ok=True); out = tmp_path / "check"
    subprocess.run(["unsquashfs", "-q", "-n", "-o", str(offset(app)), "-d", str(out), str(app), path], check=True, capture_output=True)
    return (out / path).read_bytes(), os.stat(out / path).st_mode & 0o777


def test_the_offset_is_the_end_of_the_elf_runtime(appimage):
    assert offset(appimage) == os.path.getsize(TRUE)   # a plain ELF file ends with its section headers


def test_a_swap_replaces_only_the_named_file_and_says_so_in_the_name(appimage, tmp_path):
    new = tmp_path / "libdemo-2.so"; new.write_bytes(b"new library\n")
    r = run("swap-lib.sh", appimage, "lib/libdemo.so.0=%s" % new, "--label", "demo-2", "--out", tmp_path / "out")
    assert r.returncode == 0, r.stderr
    made = tmp_path / "out" / "Demo-1.0-x86_64+demo-2" / "Demo-1.0-x86_64+demo-2.AppImage"
    assert r.stdout.strip().splitlines()[-1] == str(made) and "byte for byte" in r.stdout
    assert os.listdir(made.parent) == [made.name]   # alone in its folder: uitest run copies what sits beside an AppImage
    assert read_back(made, "lib/libdemo.so.0", tmp_path) == (b"new library\n", 0o755)   # content swapped, mode kept
    assert open(made, "rb").read(offset(appimage)) == open(appimage, "rb").read(offset(appimage))   # the same runtime in front
    assert read_back(appimage, "lib/libdemo.so.0", tmp_path / "orig") == (b"old library\n", 0o755)   # the original is untouched
    assert not [n for n in os.listdir(tmp_path / "out") if n.startswith(".swap-lib")]   # no work folder left behind


@pytest.mark.parametrize("args, says", [
    ([], "no AppImage given"),
    (["{app}"], "nothing to swap"),
    (["{app}", "lib/libdemo.so.0={new}"], "no --label: name the change"),
    (["{app}", "lib/libdemo.so.0={new}", "--label", "a b"], "may use only letters"),
    (["{app}", "lib/nosuch.so.0={new}", "--label", "x"], "'lib/nosuch.so.0' is not in"),
    (["{app}", "lib/libdemo.so={new}", "--label", "x"], "is a link (lib/libdemo.so -> libdemo.so.0): swap the file it points to"),
    (["{app}", "lib/libdemo.so.0=/no/such/file", "--label", "x"], "replacement '/no/such/file' for lib/libdemo.so.0 does not exist"),
    (["{app}", "/lib/libdemo.so.0={new}", "--label", "x"], "without a leading /"),
    (["{true}", "lib/libdemo.so.0={new}", "--label", "x"], "has no squashfs"),
    (["{new}", "lib/libdemo.so.0={new}", "--label", "x"], "is not an AppImage"),
])
def test_swap_mistakes_say_what_to_do(appimage, tmp_path, args, says):
    new = tmp_path / "new.so"; new.write_bytes(b"x")
    r = run("swap-lib.sh", *[a.format(app=appimage, new=new, true=TRUE) for a in args], "--out", tmp_path / "out")
    assert r.returncode == 2 and says in r.stderr, r.stderr
    assert not (tmp_path / "out").exists() or not os.listdir(tmp_path / "out")   # nothing made, no work folder left


def test_an_existing_result_is_not_overwritten(appimage, tmp_path):
    new = tmp_path / "new.so"; new.write_bytes(b"x")
    args = (appimage, "lib/libdemo.so.0=%s" % new, "--label", "x", "--out", tmp_path / "out")
    assert run("swap-lib.sh", *args).returncode == 0
    r = run("swap-lib.sh", *args)
    assert r.returncode == 2 and "already exists" in r.stderr


def test_text_sha_compares_code_not_files(tmp_path):
    a = tmp_path / "a"; shutil.copy(TRUE, a)
    b = tmp_path / "b"; note = tmp_path / "note"; note.write_text("an extra section, as a packaging step might add\n")
    subprocess.run(["objcopy", "--add-section", ".uitest=%s" % note, str(a), str(b)], check=True)
    assert open(a, "rb").read() != open(b, "rb").read()
    assert run("text-sha.sh", a).stdout == run("text-sha.sh", b).stdout and len(run("text-sha.sh", a).stdout.strip()) == 16
    r = run("text-sha.sh", note)
    assert r.returncode == 2 and "is not an ELF library" in r.stderr


@pytest.mark.parametrize("args, says", [
    ([], "needs REPO and RUN_ID"),
    (["Oolite", "1"], "is not owner/name"),
    (["OoliteProject/oolite", "latest"], "is not a number"),
    (["OoliteProject/oolite", "1", "../x"], "is not a plain artifact name"),
])
def test_fetch_ci_argument_mistakes_say_what_to_do(args, says):
    r = run("fetch-ci-appimage.sh", *args)
    assert r.returncode == 2 and says in r.stderr, r.stderr


FIXTURES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures")


def scene_dir(tmp_path, *fixtures):
    """A folder as weston-scene.sh writes it: sg-01.txt, sg-02.txt ... from the given scene-graph fixtures."""
    d = tmp_path / "scene"; d.mkdir()
    for i, f in enumerate(fixtures, 1): shutil.copy(os.path.join(FIXTURES, f), d / ("sg-%02d.txt" % i))
    return d


def test_the_scene_summary_shows_the_hidden_frame_and_what_the_probe_read(tmp_path):
    r = run("weston_scene.py", scene_dir(tmp_path, "weston-scene-graph-empty.txt", "weston-scene-graph-splash-hidden-frame.txt"))
    assert r.returncode == 0, r.stderr
    first, second = r.stdout.split("sg-02")
    assert "probe: no game window" in first
    subs = [l for l in second.splitlines() if l.strip().startswith("subsurface")]
    assert subs and all("unmapped, no buffer" in l for l in subs)   # libdecor-rs 0.1.3 hides its frame by unmapping (#126)
    assert "probe: framed=0" in second                              # and the probe does not count it as a title bar


def test_the_scene_summary_shows_a_drawn_frame(tmp_path):
    r = run("weston_scene.py", scene_dir(tmp_path, "weston-scene-graph-game.txt"))
    assert r.returncode == 0, r.stderr
    subs = [l for l in r.stdout.splitlines() if l.strip().startswith("subsurface")]
    assert subs and not any("unmapped" in l for l in subs) and "probe: framed=1" in r.stdout


@pytest.mark.parametrize("args, says", [
    ((), "needs LABEL and APPIMAGE"),
    (("a b", "x.AppImage"), "may use only letters"),
    (("ok", "/no/such.AppImage"), "does not exist"),
    (("ok", TRUE, "0"), "whole number from 1 to 600"),
    (("ok", TRUE, "--screen", "big"), "must be WxH"),
    (("ok", TRUE, "--colour"), "unknown option --colour"),
])
def test_weston_scene_mistakes_say_what_to_do(args, says):
    r = run("weston-scene.sh", *args)
    assert r.returncode == 2 and says in r.stderr, r.stderr


def test_the_scene_summary_refuses_a_folder_without_samples(tmp_path):
    r = run("weston_scene.py", tmp_path)
    assert r.returncode != 0 and "no sg-NN.txt" in r.stderr
