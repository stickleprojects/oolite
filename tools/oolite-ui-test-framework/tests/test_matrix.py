"""matrix: the desktop matrix (#102) and the coverage map (#99), from TEST lines written here. No display or game needed."""
import os

import pytest

from oolite_ui_test_framework import matrix, registry, report


def tl(env, test, outcome, reason="", build="b"):
    return (env, build, "test_" + test, outcome, reason)


def runs(env, test, *outcomes, reason=""):
    return [tl(env, test, o, reason if o == "skipped" else "") for o in outcomes]


def test_a_cell_counts_runs_passed_out_of_runs_measured():
    c = matrix.cell_for([(t, o, r) for _, _, t, o, r in runs("e", "has_frame", "passed", "failed", "passed")], ("test_has_frame",))
    assert (c.state, c.passed, c.runs) == (matrix.FAIL, 2, 3) and c.text() == "2/3 (FAIL)" and c.markdown() == "2/3 ❌"
    c = matrix.cell_for([(t, o, r) for _, _, t, o, r in runs("e", "has_frame", "passed", "passed", "passed")], ("test_has_frame",))
    assert c.text() == "3/3 (PASS)" and c.markdown() == "3/3 ✅" and c.markdown(coverage=True) == "tested"


def test_f12_pairs_its_two_tests_run_by_run():
    """Run 2 fails the second F12 test only: the F12 column says 2/3, not 5/6."""
    lines = runs("e", "f12_toggle", "passed", "passed", "passed") + runs("e", "f12_toggle_with_saved_window_larger_than_screen", "passed", "failed", "passed")
    c = matrix.cell_for([(t, o, r) for _, _, t, o, r in lines], dict((n, ts) for n, _, ts in matrix.CHECKS)["F12"])
    assert (c.passed, c.runs) == (2, 3)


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
    assert rows[2].cells["title bar"].text() == "0/1 (FAIL)" and rows[2].cells["focus"].state == matrix.NOT_RUN


def test_names_of_window_managers_and_sessions():
    assert matrix.wm_name("kwin", "5.27.5") == "KWin 5.27.5" and matrix.wm_name("gnome", "?") == "GNOME" and matrix.wm_name("newwm") == "Newwm"
    assert matrix.session_name("Wayland native") == "Wayland" and matrix.session_name("XWayland") == "XWayland"


def _rows():
    tests = (runs("gnome-wayland-native", "splash_has_no_title_bar", "failed", "failed") + runs("gnome-wayland-native", "has_frame", "passed", "passed")
             + runs("weston-native", "gets_focus", "skipped", "skipped", reason="NOT MEASURABLE: keyboard focus cannot be observed")
             + runs("weston-native", "splash_has_no_title_bar", "failed"))
    desc = lambda e: ("Arch", e, "Wayland")
    return matrix.build_rows(tests, "b", ["gnome-wayland-native", "weston-native"], desc)


KNOWN = [{"envs": ["gnome-wayland-native"], "check": "splash no title bar", "link": "https://github.com/OoliteProject/oolite/issues/793", "note": "libdecor-rs"}]


def test_notes_come_from_the_known_issues_then_the_skip_reason_and_never_mark_a_pass():
    rows = _rows(); notes = matrix.number_notes(rows, KNOWN)
    g, w = rows
    assert g.cells["splash no title bar"].note == 1 and notes[0] == ("libdecor-rs", KNOWN[0]["link"])
    assert w.cells["focus"].note == 2 and notes[1] == ("NOT MEASURABLE: keyboard focus cannot be observed", "")
    assert w.cells["splash no title bar"].note == 0            # a failure with no known issue gets no note: it is news
    assert g.cells["title bar"].note == 0 and g.cells["focus"].note == 0   # a pass, and a cell that did not run
    md = "\n".join(matrix.markdown(rows, notes))
    assert md.startswith("**Key:** ✅ every run passed") and "| Arch | gnome-wayland-native | Wayland | 0/2 ❌ ¹ | 2/2 ✅ |" in md
    assert "¹ libdecor-rs ([OoliteProject/oolite#793](https://github.com/OoliteProject/oolite/issues/793))" in md and "² NOT MEASURABLE" in md
    txt = matrix.text(rows, notes)
    assert "0/2 (FAIL) [1]" in txt and "N/M [2]" in txt and "[1] libdecor-rs (OoliteProject/oolite#793)" in txt and "✅" not in txt


def test_the_coverage_map_notes_only_what_cannot_be_tested():
    rows = _rows(); notes = matrix.number_notes(rows, KNOWN, coverage=True)
    assert rows[0].cells["splash no title bar"].note == 0 and notes == [("NOT MEASURABLE: keyboard focus cannot be observed", "")]
    md = "\n".join(matrix.markdown(rows, notes, coverage=True))
    assert md.startswith("**Key:** tested = ") and "| tested | tested |" in md and "❓ ¹" in md and "❌" not in md


def test_link_labels():
    assert matrix.link_label("https://github.com/stickleprojects/oolite/issues/106") == "#106"
    assert matrix.link_label("https://github.com/QaidVoid/libdecor-rs/issues/7") == "QaidVoid/libdecor-rs#7"
    assert matrix.link_label("https://example.org/bug") == "https://example.org/bug"


def test_the_shipped_known_issues_name_real_environments_and_columns():
    known = matrix.load_known(); envs, _ = registry.load()
    assert known and all(set(k["envs"]) <= set(envs) and k["check"] in matrix.COLUMNS and k["note"] for k in known)


@pytest.mark.parametrize("entry,msg", [('envs = ["kwin"]\ncheck = "speed"\nnote = "n"', "check must be one of"),
                                       ('envs = "kwin"\ncheck = "F12"\nnote = "n"', "envs must be a list"),
                                       ('envs = ["kwin"]\ncheck = "F12"', "needs a note"),
                                       ('envs = ["kwin"]\ncheck = "F12"\nnote = "n"\nfixed = true', "unknown key")])
def test_a_bad_known_issue_is_refused_with_what_is_wrong(tmp_path, entry, msg):
    p = tmp_path / "k.toml"; p.write_text("[[issue]]\n" + entry + "\n")
    with pytest.raises(matrix.KnownIssuesError, match=msg): matrix.load_known(str(p))


def test_windows_measured_names_each_window_and_its_checks():
    assert matrix.windows_measured(["has_frame", "gets_focus"]) == "game window (title bar, focus)"
    assert matrix.windows_measured(["test_splash_centred", "f12_toggle"]) == "splash (splash centred); game window (F12)"
    assert matrix.windows_measured(["environment_started"]) == ""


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
    assert "| Arch | Openbox 3.6.1 | X11 | not run | 2/2 ✅ | 0/2 ❌ |" in md
    assert "Desktop matrix. Key: 3/3 (PASS) = runs passed / runs measured" in out and "2/2 (PASS)" in out and "0/2 (FAIL)" in out


def test_coverage_writes_between_the_markers_and_a_later_file_wins(tmp_path):
    first = tmp_path / "1.raw"; first.write_text("".join(RAW % (n, n) for n in (1, 2)))
    later = tmp_path / "2.raw"; later.write_text("TEST wm=openbox build=b run=1 test=test_gets_focus outcome=skipped start=NA secs=1 "
                                                 "reason=NOT MEASURABLE: no focus here\n")
    doc = tmp_path / "coverage.md"; doc.write_text("# hand-written\n\n%s\nold table\n%s\n\nmore hand-written\n" % (report.BEGIN, report.END))
    assert report.coverage_main([str(first), str(later), "--doc", str(doc)]) == 0
    text = doc.read_text()
    assert text.startswith("# hand-written\n") and text.endswith("more hand-written\n") and "old table" not in text
    row = [l for l in text.splitlines() if l.startswith("| Arch | Openbox")][0]
    assert row.split(" | ")[3:6] == ["not run", "not run", "❓ ¹"]           # 2.raw replaced 1.raw for openbox
    assert "From: 1.raw, 2.raw." in text and "| Debian 12 | KWin | X11 | not run |" in text   # every environment gets a row
    assert "KWin | XWayland" in text and text.count("| Arch | KWin | XWayland |") == 1      # the headed KWin has no row of its own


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
