"""matrix: the desktop matrix (#102) and the coverage map (#99), from TEST lines written here. No display or game needed."""
import os

import pytest

from oolite_ui_test_framework import matrix, registry, report
from oolite_ui_test_framework.markers import Column, Window


def tl(env, test, outcome, reason="", build="b"):
    return (env, build, "test_" + test, outcome, reason)


def runs(env, test, *outcomes, reason=""):
    return [tl(env, test, o, reason if o == "skipped" else "") for o in outcomes]


def test_a_cell_counts_runs_passed_out_of_runs_measured():
    c = matrix.cell_for([(t, o, r) for _, _, t, o, r in runs("e", "has_frame", "passed", "failed", "passed")], ("test_has_frame",))
    assert (c.state, c.passed, c.runs) == (matrix.FAIL, 2, 3) and c.text() == "2/3 (FAIL)" and c.markdown() == "2/3 ❌"
    c = matrix.cell_for([(t, o, r) for _, _, t, o, r in runs("e", "has_frame", "passed", "passed", "passed")], ("test_has_frame",))
    assert c.text() == "3/3 (PASS)" and c.markdown() == "3/3 ✅" and c.markdown(coverage=True) == "✅"


def test_a_column_with_two_tests_pairs_them_run_by_run_and_names_the_one_that_failed():
    """Run 2 fails the second test only: the column says 2/3, not 5/6, and the note names that test, its runs and its reason."""
    lines = runs("e", "a", "passed", "passed", "passed") + [tl("e", "b", o, r) for o, r in (("passed", ""), ("failed", "still full screen"), ("passed", ""))]
    c = matrix.cell_for([(t, o, r) for _, _, t, o, r in lines], ("test_a", "test_b"))
    assert (c.passed, c.runs, c.tests) == (2, 3, 2) and c.failures == [("test_b", 1, 3, "still full screen")]
    assert matrix.failed_tests_note(Column.UNCLASSIFIED, c) == "other: `b` failed in 1 of 3 runs (still full screen)"


def test_f12_is_two_columns_in_old_raw_files_too():
    assert matrix.LEGACY["test_f12_toggle"][0] == Column.F12
    assert matrix.LEGACY["test_f12_toggle_with_saved_window_larger_than_screen"][0] == Column.F12_LARGER_THAN_SCREEN


def test_skips_become_not_applicable_not_measurable_or_not_run():
    cell = lambda why: matrix.cell_for([("test_gets_focus", "skipped", why)] * 3, ("test_gets_focus",))
    assert cell("NOT APPLICABLE: tiles windows").state == matrix.NA and cell("NOT APPLICABLE: x").markdown() == "➖"
    assert cell("NOT MEASURABLE: no probe").state == matrix.NM and cell("NOT MEASURABLE: x").text() == "N/M"
    assert cell("NOT TESTED: toggle not run").state == matrix.NOT_RUN and cell("NOT TESTED: x").markdown() == "not run"
    assert matrix.cell_for([], ("test_gets_focus",)).state == matrix.NOT_RUN


def test_rows_name_os_window_manager_and_session_sorted_and_an_environment_that_never_ran_is_not_run():
    tests = runs("b-env", "has_frame", "passed") + runs("a-env", "has_frame", "failed")
    desc = {"a-env": ("Ubuntu 26.04", "GNOME 50.1", "Wayland"), "b-env": ("Arch", "KWin 6.8.4", "XWayland"),
            "c-env": ("Arch", "KWin 6.8.4", "X11")}
    rows = matrix.build_rows(tests, "b", ["a-env", "b-env", "c-env"], desc.get, {"c-env": "setup error"})
    assert [(r.os, r.wm, r.session) for r in rows] == [desc["c-env"], desc["b-env"], desc["a-env"]]   # OS, WM, then X11 < XWayland < Wayland
    assert all(c.state == matrix.NOT_RUN and c.reason == "setup error" for c in rows[0].cells.values())
    assert rows[2].cells[Column.TITLE_BAR].text() == "0/1 (FAIL)" and list(rows[2].cells) == [Column.TITLE_BAR]   # only columns with data


def test_names_of_window_managers_and_sessions():
    names = {k: f.name for k, f in registry.families(registry.load()[0]).items()}   # [families.*] in environments.toml (#121)
    assert matrix.wm_name("kwin", "5.27.5", names) == "KWin 5.27.5" and matrix.wm_name("gnome", "?", names) == "GNOME"
    assert matrix.wm_name("newwm", "", names) == "Newwm" and matrix.wm_name("kwin") == "Kwin"   # no table: capitalised, as old raw files had it
    assert [matrix.wm_name(f, "", names) for f in ("xfwm4", "openbox", "marco", "muffin", "mutter", "sway", "weston")] == [
        "Xfwm4", "Openbox", "Marco", "Muffin", "Mutter", "Sway", "Weston"]   # as the names the report showed before #121
    assert matrix.session_name("Wayland native") == "Wayland" and matrix.session_name("XWayland") == "XWayland"


def _rows():
    tests = (runs("gnome-wayland-native", "splash_has_no_title_bar", "failed", "failed") + runs("gnome-wayland-native", "has_frame", "passed", "passed")
             + runs("weston-native", "gets_focus", "skipped", "skipped", reason="NOT MEASURABLE: keyboard focus cannot be observed")
             + runs("weston-native", "splash_has_no_title_bar", "failed"))
    desc = lambda e: ("Arch", e, "Wayland")
    return matrix.build_rows(tests, "b", ["gnome-wayland-native", "weston-native"], desc)


KNOWN = [{"envs": ["gnome-wayland-native"], "columns": (Column.SPLASH_NO_TITLE_BAR,), "link": "https://github.com/OoliteProject/oolite/issues/793", "note": "libdecor-rs"}]


def test_notes_come_from_the_known_issues_then_the_skip_reason_and_never_mark_a_pass():
    rows = _rows(); notes = matrix.number_notes(rows, KNOWN)
    g, w = rows
    assert g.cells[Column.SPLASH_NO_TITLE_BAR].note == 1 and notes[0] == ("libdecor-rs", KNOWN[0]["link"])
    assert w.cells[Column.FOCUS].note == 2 and notes[1] == ("NOT MEASURABLE: keyboard focus cannot be observed", "")
    assert w.cells[Column.SPLASH_NO_TITLE_BAR].note == 0            # a failure with no known issue gets no note: it is news
    assert g.cells[Column.TITLE_BAR].note == 0 and g.cells[Column.FOCUS].note == 0   # a pass, and a cell that did not run
    md = "\n".join(matrix.markdown(rows, notes))
    assert md.startswith("| Key | |\n|---|---|\n| ✅ every run passed | ❌ at least one run failed |") and "| Arch | gnome-wayland-native | Wayland | 0/2 ❌ ¹ | 2/2 ✅ |" in md
    assert "¹ libdecor-rs ([OoliteProject/oolite#793](https://github.com/OoliteProject/oolite/issues/793))" in md and "² NOT MEASURABLE" in md
    txt = matrix.text(rows, notes)
    assert "0/2 (FAIL) [1]" in txt and "N/M [2]" in txt and "[1] libdecor-rs (OoliteProject/oolite#793)" in txt and "✅" not in txt


def test_the_coverage_map_notes_only_what_cannot_be_tested():
    rows = _rows(); notes = matrix.number_notes(rows, KNOWN, coverage=True)
    assert rows[0].cells[Column.SPLASH_NO_TITLE_BAR].note == 0 and notes == [("NOT MEASURABLE: keyboard focus cannot be observed", "")]
    md = "\n".join(matrix.markdown(rows, notes, coverage=True))
    assert md.startswith("| Key | |\n|---|---|\n| ✅ we run this check here | ❌ we do not run it here yet |") and "| ✅ | ✅ |" in md and "❓ ¹" in md
    assert "| Arch | gnome-wayland-native | Wayland | ✅ | ✅ | ❌ |" in md   # a failed check still counts as run; ❌ = not run there


def test_link_labels():
    assert matrix.link_label("https://github.com/stickleprojects/oolite/issues/106") == "#106"
    assert matrix.link_label("https://github.com/QaidVoid/libdecor-rs/issues/7") == "QaidVoid/libdecor-rs#7"
    assert matrix.link_label("https://example.org/bug") == "https://example.org/bug"


def test_the_shipped_known_issues_name_real_environments_and_columns():
    known = matrix.load_known(); envs, _ = registry.load()
    assert known and all(set(k["envs"]) <= set(envs) and k["columns"] and k["note"] for k in known)
    assert any(Column.F12_LARGER_THAN_SCREEN in k["columns"] for k in known)   # the F12 issues cover both F12 columns


def test_a_known_issue_names_its_columns_by_label_or_name_or_a_list(tmp_path):
    p = tmp_path / "k.toml"
    p.write_text('[[issue]]\nenvs = ["kwin"]\ncheck = ["F12", "F12_LARGER_THAN_SCREEN"]\nnote = "n"\n[[issue]]\nenvs = ["kwin"]\ncheck = "title bar"\nnote = "n"\n')
    assert [k["columns"] for k in matrix.load_known(str(p))] == [(Column.F12, Column.F12_LARGER_THAN_SCREEN), (Column.TITLE_BAR,)]


@pytest.mark.parametrize("entry,msg", [('envs = ["kwin"]\ncheck = "speed"\nnote = "n"', "check must be one of"),
                                       ('envs = "kwin"\ncheck = "F12"\nnote = "n"', "envs must be a list"),
                                       ('envs = ["kwin"]\ncheck = "F12"', "needs a note"),
                                       ('envs = ["kwin"]\ncheck = "F12"\nnote = "n"\nfixed = true', "unknown key")])
def test_a_bad_known_issue_is_refused_with_what_is_wrong(tmp_path, entry, msg):
    p = tmp_path / "k.toml"; p.write_text("[[issue]]\n" + entry + "\n")
    with pytest.raises(matrix.KnownIssuesError, match=msg): matrix.load_known(str(p))


def test_windows_measured_names_each_window_and_its_checks():
    assert matrix.windows_measured(["has_frame", "gets_focus"]) == "game window (title bar, focus)"
    assert matrix.windows_measured(["test_splash_centred", "f12_toggle"]) == "splash (centred); game window (F12)"
    assert matrix.windows_measured(["environment_started"]) == ""


# ---- columns and windows from the TEST lines (#109)

def test_columns_come_from_the_tags_in_column_order_with_unclassified_last():
    tags = {"test_new": ("keys", "main"), "test_x": ("unclassified", "main"), "test_has_frame": ("title_bar", "main"), "test_y": ("future_col", "-")}
    tests = runs("e", "x", "passed") + runs("e", "new", "failed") + runs("e", "has_frame", "passed") + runs("e", "y", "passed")
    rows = matrix.build_rows(tests, "b", ["e"], lambda e: ("Arch", e, "X11"), tags=tags)
    assert list(rows[0].cells) == [Column.TITLE_BAR, Column.KEYS, Column.UNCLASSIFIED]
    assert rows[0].cells[Column.UNCLASSIFIED].tests == 2      # a column this code does not know is unclassified too
    every = matrix.build_rows(tests, "b", ["e"], lambda e: ("Arch", e, "X11"), tags=tags, all_columns=True)
    assert list(every[0].cells) == list(Column) and every[0].cells[Column.F12].state == matrix.NOT_RUN
    tagged = matrix.build_rows(runs("e", "has_frame", "passed"), "b", ["e"], lambda e: ("Arch", e, "X11"), tags=tags, all_columns=True)
    assert list(tagged[0].cells) == [c for c in Column if c != Column.UNCLASSIFIED]   # no untagged test: no unclassified column


def test_a_test_with_tags_wins_over_the_legacy_mapping_and_an_unknown_old_test_is_left_out():
    assert matrix.tag_of("test_has_frame", {"test_has_frame": ("focus", "splash")}) == (Column.FOCUS, (Window.SPLASH,))
    assert matrix.tag_of("test_has_frame") == (Column.TITLE_BAR, (Window.MAIN,)) and matrix.tag_of("test_something_else") is None
    assert matrix.tag_of("test_environment_started") == (Column.PRECONDITIONS, ())
    assert matrix.parse_windows("splash,main") == (Window.SPLASH, Window.MAIN) and matrix.parse_windows("-") == ()


def test_windows_measured_come_from_the_tags():
    tags = {"test_a": ("keys", "splash"), "test_b": ("preconditions", "-")}
    assert matrix.windows_measured(["a", "b"], tags) == "splash (keys)"


# ---- in the report and the coverage map

RAW = ("TEST wm=openbox build=b run=%d test=test_has_frame outcome=passed start=NA secs=1 reason=\n"
       "TEST wm=openbox build=b run=%d test=test_gets_focus outcome=failed start=NA secs=1 reason=no focus\n")


def test_the_report_prints_the_desktop_matrix_in_place_of_the_failure_counts(tmp_path, capsys):
    raw = tmp_path / "r.raw"
    raw.write_text("".join(RAW % (n, n) for n in (1, 2)) + "WMVER wm=openbox version=3.6.1\n")
    report.set_registry(registry.load()[0])
    report.main([str(raw), str(tmp_path / "r.md"), "--control", "b", "--minruns", "2"])
    md = (tmp_path / "r.md").read_text(); out = capsys.readouterr().out
    assert "## Desktop matrix" in md and "Failure counts per cell" not in md
    assert "| Arch | Openbox 3.6.1 | X11 | 2/2 ✅ | 0/2 ❌ |" in md and "splash no title bar" not in md   # only columns with results
    assert "Desktop matrix. Key: 3/3 (PASS) = runs passed / runs measured" in out and "2/2 (PASS)" in out and "0/2 (FAIL)" in out


def test_test_lines_with_and_without_a_screen_size_give_the_same_matrix(tmp_path):
    """screen= on TEST lines is new: raw files written before it must still make the same desktop matrix. (The per-screen runs table
    after it shows '-' for the old file, which does not record the screen.)"""
    report.set_registry(registry.load()[0])
    mds = []
    for name, raw_text in (("old", RAW), ("new", RAW.replace("build=b run=", "build=b screen=1920x1080 run="))):
        raw = tmp_path / (name + ".raw")
        raw.write_text("".join(raw_text % (n, n) for n in (1, 2)) + "WMVER wm=openbox version=3.6.1\n")
        report.main([str(raw), str(tmp_path / (name + ".md")), "--control", "b", "--minruns", "2"])
        md = (tmp_path / (name + ".md")).read_text(); mds.append(md[md.index("## Desktop matrix"):md.index("## Runs with every")])
    assert "| Arch | Openbox 3.6.1 | X11 | 2/2 ✅ | 0/2 ❌ |" in mds[1] and mds[0] == mds[1]


def test_the_report_reads_columns_from_test_lines_and_can_show_every_column(tmp_path):
    raw = tmp_path / "r.raw"
    raw.write_text("".join("TEST wm=openbox build=b run=%d test=test_new_thing column=keys window=main outcome=%s start=NA secs=1 reason=%s\n"
                           % (n, o, r) for n, o, r in ((1, "passed", ""), (2, "failed", "no highlight"))) +
                   "".join("TEST wm=openbox build=b run=%d test=test_other column=unclassified window=main outcome=passed start=NA secs=1 reason=\n" % n
                           for n in (1, 2)))
    report.set_registry(registry.load()[0])
    report.main([str(raw), str(tmp_path / "r.md"), "--control", "b", "--minruns", "2"])
    md = (tmp_path / "r.md").read_text()
    assert "| OS | Window manager | Session | game window | other |" in md and "| | | | **keys** | **other** |" in md and "| 1/2 ❌ | 2/2 ✅ |" in md
    assert "- **Windows measured:** game window (keys, other)" in md
    report.main([str(raw), str(tmp_path / "all.md"), "--control", "b", "--minruns", "2", "--all-columns"])
    assert "| **no title bar** | **centred** | **title bar** |" in (tmp_path / "all.md").read_text()


def test_coverage_writes_between_the_markers_and_a_later_file_wins(tmp_path):
    first = tmp_path / "1.raw"; first.write_text("".join(RAW % (n, n) for n in (1, 2)))
    later = tmp_path / "2.raw"; later.write_text("TEST wm=openbox build=b run=1 test=test_gets_focus outcome=skipped start=NA secs=1 "
                                                 "reason=NOT MEASURABLE: no focus here\n")
    doc = tmp_path / "coverage.md"; doc.write_text("# hand-written\n\n%s\nold table\n%s\n\nmore hand-written\n" % (report.BEGIN, report.END))
    assert report.coverage_main([str(first), str(later), "--doc", str(doc)]) == 0
    text = doc.read_text()
    assert text.startswith("# hand-written\n") and text.endswith("more hand-written\n") and "old table" not in text
    row = [l for l in text.splitlines() if l.startswith("| Arch | Openbox")][0]
    cols = list(Column)[:-1]; cell = dict(zip(cols, row.split(" | ")[3:]))
    assert (cell[Column.TITLE_BAR], cell[Column.FOCUS]) == ("❌", "❓ ¹")    # 2.raw replaced 1.raw for openbox
    assert "From: 1.raw, 2.raw." in text and "| Debian 12 | KWin | X11 | ❌ |" in text   # every environment gets a row
    assert "KWin | XWayland" in text and text.count("| Arch | KWin | XWayland |") == 1      # the headed KWin has no row of its own
    assert "| **F12 big** |" in text and "| game window F12 big | F12 with a saved window larger than the screen |" in text and "unclassified" not in text   # every check column; unclassified only when a test is in it


def test_coverage_without_markers_or_raw_files_says_what_to_do(tmp_path, capsys):
    raw = tmp_path / "1.raw"; raw.write_text(RAW % (1, 1))
    doc = tmp_path / "c.md"; doc.write_text("no markers\n")
    assert report.coverage_main([str(raw), "--doc", str(doc)]) == 2 and report.BEGIN in capsys.readouterr().err
    assert report.coverage_main([str(tmp_path / "nope.raw"), "--doc", str(doc)]) == 2 and "no such raw file" in capsys.readouterr().err


def test_the_shipped_coverage_map_has_its_markers():
    assert report.write_coverage.__doc__ and open(report.COVERAGE_DOC).read().count(report.BEGIN) == 1
    assert os.path.basename(report.COVERAGE_DOC) == "coverage.md"


def test_every_pass_count_reads_runs_passed_then_the_verdict():
    assert report.count(3, 3) == "3/3 (PASS)" and report.count(0, 3) == "0/3 (FAIL)" and report.count(0, 0) == "0/0 (not measured)"


@pytest.mark.parametrize("fa,na,fb,nb", [(0, 10, 5, 10), (10, 10, 0, 10), (5, 5, 5, 5), (0, 3, 3, 3), (5, 5, 0, 5)])
def test_failure_counts_in_comparisons_are_said_in_words(fa, na, fb, nb):
    _, detail = report.crit_outcome(fa, na, fb, nb, 5)
    assert " of " in detail and not __import__("re").search(r"\d+/\d+", detail), detail
