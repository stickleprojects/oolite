"""git_modes (#100): a #! file recorded by git as 100644 is named, with the fix; the disk's mode does not matter."""
import io
import types

from oolite_ui_test_framework import git_modes

LS = (b"100755 aaa 0\ttools/oolite-ui-test-framework/uitest.py\0"
      b"100644 bbb 0\ttools/oolite-ui-test-framework/stages/desktops/gnome/wayland/splash_pick.py\0"
      b"100644 ccc 0\ttools/oolite-ui-test-framework/stages/common/lib.sh\0"
      b"120000 ddd 0\ttools/oolite-ui-test-framework/link\0")
CONTENT = {"tools/oolite-ui-test-framework/uitest.py": b"#!/usr/bin/env python3\n",
           "tools/oolite-ui-test-framework/stages/desktops/gnome/wayland/splash_pick.py": b"#!/usr/bin/env python3\n",
           "tools/oolite-ui-test-framework/stages/common/lib.sh": b"# sourced, no #! line\n"}


def fake_git(ls=LS, ls_code=0):
    def run(cmd, **kw):
        if cmd[:2] == ["git", "ls-files"]: return types.SimpleNamespace(returncode=ls_code, stdout=ls, stderr=b"fatal: not a git repository")
        if cmd[:3] == ["git", "cat-file", "blob"]: return types.SimpleNamespace(returncode=0, stdout=CONTENT.get(cmd[3][1:], b""), stderr=b"")
        raise AssertionError(cmd)
    return run


def test_parse_keeps_regular_files_only():
    assert [m for m, _ in git_modes.parse_ls_files(LS)] == ["100755", "100644", "100644"]


def test_a_shebang_file_recorded_644_is_named_with_the_fix():
    out = io.StringIO()
    assert git_modes.main(run=fake_git(), out=out) == 1
    text = out.getvalue()
    assert "git update-index --chmod=+x tools/oolite-ui-test-framework/stages/desktops/gnome/wayland/splash_pick.py" in text
    assert "lib.sh" not in text and "uitest.py" not in text   # a sourced helper (no #!) and a correctly committed script


def test_all_executable_passes_and_git_errors_are_not_a_pass():
    ok = LS.replace(b"100644 bbb", b"100755 bbb")
    out = io.StringIO()
    assert git_modes.main(run=fake_git(ok), out=out) == 0 and "committed executable" in out.getvalue()
    assert git_modes.main(run=fake_git(ls_code=128), out=io.StringIO()) == 2
    assert git_modes.main(run=fake_git(ls=b""), out=io.StringIO()) == 2   # run from the wrong folder: nothing listed is not a pass
