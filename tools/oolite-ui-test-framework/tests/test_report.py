"""report: statistics and the Markdown report made from raw result files (fixtures/ and small raw files written to tmp_path).
Includes the module's own --selftest."""
import re
import os

from oolite_ui_test_framework import registry, report

DATA = os.path.join(os.path.dirname(__file__), "fixtures")


def render(tmp_path, raw, **kw):
    out = str(tmp_path / "r.md")
    argv = [os.path.join(DATA, raw), out, "--control", kw.pop("control", "base"), "--minruns", str(kw.pop("minruns", 5)), "--registry", registry.DEFAULT_PATH]
    for k, v in kw.items(): argv += ["--" + k.replace("_", "-"), str(v)]
    rc = report.main(argv)
    return rc, open(out).read()


def test_selftest():
    assert report.selftest() == 0


def test_marco_is_fixed_by_candidate(tmp_path):
    rc, md = render(tmp_path, "matrix2-arch.raw", candidates="opt1")
    assert rc == 0
    head = md.split("## Environment")[0]
    assert "- FIXED: %s" % report.desk("marco") in head and "base (control) fails on:" in head and "NOT TESTED" in head
    cov = [l for l in head.splitlines() if l.startswith("| %s |" % report.desk("marco"))][0]
    assert "FIXED" in cov and "WORKS" in cov          # frame/focus FIXED, centred WORKS


def test_wayland_spike_na_is_not_a_failure(tmp_path):
    rc, md = render(tmp_path, "wayland-spike.raw", minruns=3)
    assert rc == 0
    row = [l for l in md.split("## Coverage")[1].splitlines() if l.startswith("| %s |" % report.desk("weston-native"))][0]
    assert row.count("NOT MEASURABLE") == len(report.MAIN_CRITS) and "FAIL" not in row     # every criterion, none failed


def test_rows_sorted_like_the_desktop_matrix_os_then_window_manager(tmp_path):
    _, md = render(tmp_path, "matrix3-debian.raw")
    sec = md.split("## Results per cell")[1].split("\n## ")[0]
    names = [l.split(" | ")[0][2:] for l in sec.splitlines() if " · " in l]
    keys = [[x.lower() for x in n.split(" · ")[:2]] for n in names]
    assert len(names) > 1 and keys == sorted(keys)


def test_regression_gives_exit_code_1(tmp_path):
    raw = tmp_path / "x.raw"
    rows = ["RESULT wm=marco build=%s screen=3840x1080 run=%d frame=%d focus=1 dx=0 dy=0 centred=1 exited=0 tol=40" % (b, i, 0 if b == "cand" else 1)
            for b in ("base", "cand") for i in range(1, 11)]
    raw.write_text("\n".join(rows) + "\n")
    out = str(tmp_path / "o.md")
    assert report.main([str(raw), out, "--control", "base", "--candidates", "cand", "--minruns", "10"]) == 1
    md = open(out).read()
    assert "| 🔴 REGRESSED | 1 | " in md.split("## Coverage")[0]                       # in the Summary, on the first screen (#112)
    assert "**FAIL**" in md.split("## Verdict detail")[1].split("\n## ")[0]


def test_tolerance_rejudges_recorded_geometry(tmp_path):
    raw = tmp_path / "t.raw"
    rows = ["RESULT wm=marco build=%s screen=3840x1080 run=%d frame=1 focus=1 dx=57 dy=0 centred=0 exited=0 tol=40 outer=1280x720+1337+200 mon=3840x1080+0+0" % (b, i)
            for b in ("base",) for i in range(1, 6)]
    raw.write_text("\n".join(rows) + "\n")
    cells40, _ = report.load(str(raw), 40); cells60, _ = report.load(str(raw), 60)
    f40 = report.fails(cells40[("marco", "3840x1080", "base")])["centred"]; f60 = report.fails(cells60[("marco", "3840x1080", "base")])["centred"]
    assert f40 == (5, 5) and f60 == (0, 5)


def test_outcome_words_per_criterion():
    co = lambda *a: report.crit_outcome(*a)[0]
    assert co(0, 10, 0, 10, 10) == "WORKS" and co(0, 5, 0, 5, 10) == "NEEDS MORE RUNS"
    assert co(10, 10, 0, 10, 10) == "FIXED" and co(10, 10, 10, 10, 10) == "STILL BROKEN"
    assert co(0, 10, 6, 10, 10) == "REGRESSED" and co(0, 3, 3, 3, 10) == "SUSPECT" and co(0, 0, 0, 0, 5) == "NOT MEASURABLE"
    assert "tested 5 runs, all passed, below 10 needed" in report.crit_outcome(0, 5, 0, 5, 10)[1]


def test_untested_environments_listed_with_reason(tmp_path):
    raw = tmp_path / "s.raw"
    raw.write_text("SKIP wm=kwin screen=3840x1080 build=cand reason=not available: docker missing\n"
                   "RESULT wm=marco build=base screen=3840x1080 run=1 frame=1 focus=1 dx=0 dy=0 centred=1 exited=0 tol=40\n"
                   "RESULT wm=marco build=cand screen=3840x1080 run=1 frame=1 focus=1 dx=0 dy=0 centred=1 exited=0 tol=40\n")
    out = str(tmp_path / "o.md"); report.main([str(raw), out, "--control", "base", "--minruns", "5", "--registry", registry.DEFAULT_PATH])
    md = open(out).read()
    assert [l for l in md.splitlines() if l.startswith("| %s |" % report.desk("kwin")) and "NOT TESTED" in l and "docker missing" in l]
    assert [l for l in md.splitlines() if l.startswith("| %s |" % report.desk("marco")) and "NEEDS MORE RUNS" in l]


def test_clean_runs_score(tmp_path):
    rc, md = render(tmp_path, "matrix2-arch.raw", candidates="opt1")
    assert "## Runs with every measured criterion passing" in md
    assert "Control failures are baseline results, not candidate failures" in md
    assert "pytest's failed count includes tests from both builds" in md
    assert re.search(r"- Runs with every measured criterion passing: .*\d+/\d+", md)
    from oolite_ui_test_framework import report
    ok = {"wm": "m", "screen": "s", "build": "b", "frame": "1", "focus": "1", "exited": "0"}
    assert report.clean_runs([ok, dict(ok, focus="0"), ok]) == (2, 3)


def test_what_ran_where_grid_and_skip_reasons(tmp_path):
    raw = tmp_path / "g.raw"
    raw.write_text("\n".join([
        "TEST wm=marco build=b run=1 test=test_has_frame outcome=passed start=NA secs=1 reason=",
        "TEST wm=marco build=b run=2 test=test_has_frame outcome=failed start=NA secs=1 reason=no frame",
        "TEST wm=weston-native build=b run=1 test=test_has_frame outcome=skipped start=NA secs=0 reason=NOT MEASURABLE: no probe",
        "TEST wm=weston-native build=b run=1 test=test_title_menu_is_displayed outcome=skipped start=NA secs=0 reason=NOT MEASURABLE: no probe"]) + "\n")
    report.load(str(raw))
    g = "\n".join(report.test_grid(report.TESTS, ["b"]))
    assert "| environment | has_frame | title_menu_is_displayed |" in g
    assert "| 1/2 (FAIL) |  |" in g and "| – | – |" in g
    assert "- NOT MEASURABLE: no probe: has_frame (weston-native); title_menu_is_displayed (weston-native)" in g


def test_grid_lists_environments_that_never_ran(tmp_path):
    raw = tmp_path / "g.raw"
    raw.write_text("TEST wm=marco build=b run=1 test=test_has_frame outcome=passed start=NA secs=1 reason=\n"
                   "HARD wm=kwin screen=1920x1080 build=b reason=kwin failed to start\n")
    report.load(str(raw))
    g = "\n".join(report.test_grid(report.TESTS, ["b"]))
    assert "| – |" in g.split(report.desk("kwin"), 1)[1] and "- hard failure: kwin failed to start: every test (kwin)" in g


def test_limits_table_lists_what_an_environment_cannot_measure_and_drops_fixed_ones(tmp_path):
    """'What cannot be tested where': built from the skip reasons, so a limit drops off once the test is measured there; a run choice
    (NOT TESTED) is not a limit."""
    raw = tmp_path / "l.raw"
    raw.write_text("\n".join([
        "TEST wm=marco build=b run=1 test=test_gets_focus outcome=passed start=NA secs=1 reason=",
        "TEST wm=weston-xwayland build=b run=1 test=test_gets_focus outcome=skipped start=NA secs=0 reason=NOT MEASURABLE: keyboard focus cannot be observed",
        "TEST wm=weston-native build=b run=1 test=test_gets_focus outcome=skipped start=NA secs=0 reason=NOT MEASURABLE: keyboard focus cannot be observed",
        "TEST wm=weston-native build=b run=1 test=test_has_frame outcome=skipped start=NA secs=0 reason=NOT MEASURABLE: no probe",
        "TEST wm=marco build=b run=1 test=test_f12_toggle outcome=skipped start=NA secs=0 reason=NOT TESTED: no --ui-toggle",
        "TEST wm=kwin build=b run=1 test=test_has_frame outcome=skipped start=NA secs=0 reason=NOT MEASURABLE: flaky probe",
        "TEST wm=kwin build=b run=2 test=test_has_frame outcome=passed start=NA secs=1 reason="]) + "\n")
    report.load(str(raw))
    t = "\n".join(report.limits_table(report.TESTS))
    rows = [l for l in t.splitlines() if l.startswith("| ") and not l.startswith("| test |")]
    assert "## What cannot be tested where" in t and not [l for l in rows if "f12_toggle" in l]   # NOT TESTED is a run choice
    row = [l for l in t.splitlines() if l.startswith("| gets_focus |")][0]
    assert row.count("L") == 2 and row.endswith("| 1 of 4 environments |")             # weston-xwayland and weston-native; measured on marco
    assert "- **L1** NOT MEASURABLE: keyboard focus cannot be observed" in t
    header = [l for l in t.splitlines() if l.startswith("| test |")][0]
    assert report.desk("kwin") not in header and report.desk("weston-native") in header   # kwin measured has_frame in run 2
    assert not [l for l in t.splitlines() if l.startswith("| has_frame |") and l.count("L") != 1]


def test_every_report_states_what_a_pass_covers(tmp_path, capsys):
    """#68: a pass is only a statement about the tests and environments listed, so every report says which, and what is never covered."""
    rc, md = render(tmp_path, "matrix2-arch.raw", candidates="opt1")
    head = md.split("## Verdict detail")[0]
    assert "<details><summary>What a pass covers" in head and "It is not a statement that the build works." in head   # folded, after Evidence (#112)
    assert md.index("## Evidence") < md.index("## What a pass covers")
    sec = md.split("## What a pass covers")[1].split("\n## ")[0]
    assert "- **Tests measured:** " in sec and "- **Where:** " in sec
    for never in ("gameplay beyond the title menu", "HTTPS", "sound", "GPU rendering", "real desktops"):
        assert never in sec
    out = capsys.readouterr().out
    assert re.search(r"^Scope: \d+ test\(s\) on (the [a-z ]+|no window) in \d+ environment\(s\).*not covered: gameplay, HTTPS, sound, GPU", out, re.M)


def test_scope_lists_only_measured_tests_and_environments(tmp_path):
    raw = tmp_path / "s.raw"
    raw.write_text("\n".join([
        "TEST wm=openbox build=b run=1 test=test_has_frame outcome=passed start=NA secs=1 reason=",
        "TEST wm=openbox build=b run=1 test=test_gets_focus outcome=failed start=NA secs=1 reason=no focus",
        "TEST wm=weston-native build=b run=1 test=test_has_frame outcome=skipped start=NA secs=0 reason=NOT MEASURABLE: no probe"]) + "\n")
    report.set_registry(registry.load(registry.DEFAULT_PATH)[0])
    report.load(str(raw))
    L, line = report.scope_section(report.TESTS, ["b"])
    sec = "\n".join(L)
    assert "- **Tests measured:** has_frame, gets_focus" in sec
    assert "1 environment(s): " + report.desk("openbox") in sec and report.desk("weston-native") not in sec   # skipped: not covered
    assert "Docker images arch, software rendering" in sec
    report.REG["gnome-x"] = dict(report.REG["openbox"], image="")      # a stages environment names no image
    sec2 = "\n".join(report.scope_section([("openbox", "b", "test_has_frame", "passed", ""), ("gnome-x", "b", "test_has_frame", "passed", "")], ["b"])[0])
    assert "Docker images stages/arch, software rendering" in sec2
    assert line.startswith("Scope: 2 test(s) on the game window in 1 environment(s) (containers, software rendering)")
    assert "- **Windows measured:** game window (title bar, focus)" in sec


def test_a_clean_control_fails_on_nothing_not_nothing_measured(tmp_path, capsys):
    """'fails on: nothing measured' read as if no test ran; with measured, passing runs it is 'nothing'."""
    raw = tmp_path / "c.raw"
    raw.write_text("RESULT wm=openbox build=b screen=1920x1080 run=1 frame=1 focus=1 dx=0 dy=0 centred=1 exited=0 tol=40 crashed=0 "
                   "gl_errors=0 renders=1 splash_centred=1\n")
    report.main([str(raw), str(tmp_path / "c.md"), "--control", "b", "--minruns", "1", "--registry", registry.DEFAULT_PATH])
    assert "- b fails on: nothing\n" in capsys.readouterr().out


def test_centring_counts_nowhere_where_placement_is_random(tmp_path, capsys):
    """weston-native places every window at random (random_placement), so its tests skip centring as NOT APPLICABLE. The summary judged
    the RESULT line's centring anyway and said "fails on ... splash_centred+centred" for a run whose tests all passed (#53)."""
    raw = tmp_path / "w.raw"
    raw.write_text("RESULT wm=weston-native build=b screen=1920x1080 run=1 frame=1 focus=1 dx=300 dy=-200 centred=0 exited=0 tol=40 "
                   "crashed=0 gl_errors=0 renders=1 splash_centred=0 splash_dx=500 splash_dy=100 splash_frame=0 t_ok=1 t_frame=1 t_focus=1 "
                   "t_dx=400 t_dy=90 t_centred=0\n")
    report.main([str(raw), str(tmp_path / "w.md"), "--control", "b", "--minruns", "1", "--registry", registry.DEFAULT_PATH])
    out = capsys.readouterr().out
    assert "- b fails on: nothing\n" in out and "centred" not in out.split("fails on:")[1].splitlines()[0]


def test_distro_is_shown_in_the_environment_name():
    """#74: openbox on the Fedora host must not read as the Arch openbox row."""
    report.set_registry(registry.load(registry.DEFAULT_PATH)[0])
    assert report.wm_info("openbox-fedora")[1].endswith("(X11, Fedora 44)")
    assert report.wm_info("openbox")[1].endswith("(X11)")


def test_an_environment_that_never_ran_is_named_and_fails_the_run(tmp_path, capsys):
    """#105: one environment passed, the other hit a hard failure before any test ran. The summary said "fails on: nothing",
    "Result: 3 passed" and PASS; now it names the environment that never ran, and the run fails."""
    from oolite_ui_test_framework import hostrun
    raw = tmp_path / "h.raw"
    ok = ("RESULT wm=openbox build=b screen=1920x1080 run=%d frame=1 focus=1 dx=0 dy=0 centred=1 exited=0 tol=40 crashed=0 gl_errors=0 "
          "renders=1 splash_centred=1\n")
    raw.write_text("".join(ok % n for n in (1, 2, 3)) + "HARD wm=marco screen=1920x1080 build=b reason=shutil.py:608: Error\n")
    report.main([str(raw), str(tmp_path / "h.md"), "--control", "b", "--minruns", "1", "--registry", registry.DEFAULT_PATH])
    out = capsys.readouterr().out
    assert "NOT TESTED (never ran, so neither passed nor failed): " + report.desk("marco") + " (shutil.py:608: Error)" in out
    assert "Result: 3 passed, 1 environment(s) not tested" in out
    assert hostrun.exit_code(report.LAST, "h.md") == hostrun.EXIT_FAIL
    assert "NOT TESTED: " in capsys.readouterr().out
    raw.write_text("".join(ok % n for n in (1, 2, 3)))   # the same run without the hard failure still passes
    report.main([str(raw), str(tmp_path / "h.md"), "--control", "b", "--minruns", "1", "--registry", registry.DEFAULT_PATH])
    assert report.LAST["not_tested"] == [] and hostrun.exit_code(report.LAST, "h.md") == hostrun.EXIT_PASS


def test_the_report_says_which_decoration_plugin_was_loaded_and_if_host_gtk_came_in(tmp_path):
    raw = tmp_path / "d.raw"
    rec = ("RESULT wm=gnome-wayland-native build=b screen=1920x1080 run=%d frame=1 focus=1 dx=0 dy=0 centred=1 exited=0 tol=40 "
           "decor_plugin=%s host_gtk=%s\n")
    raw.write_text(rec % (1, "gtk:host", 1) + rec % (2, "gtk:host", 1) + rec % (3, "none", 0)
                   + "RESULT wm=openbox build=b screen=1920x1080 run=1 frame=1 focus=1 dx=0 dy=0 centred=1 exited=0 tol=40\n")
    report.set_registry(registry.load(registry.DEFAULT_PATH)[0])
    report.main([str(raw), str(tmp_path / "d.md"), "--control", "b", "--minruns", "1"])
    md = (tmp_path / "d.md").read_text()
    row = [l for l in md.split("## Window decorations loaded")[1].splitlines() if l.startswith("| %s |" % report.desk("gnome-wayland-native"))][0]
    assert "gtk:host (2), none (1)" in row and "yes, in 2 of 3 runs" in row
    assert report.desk("openbox") not in md.split("## Window decorations loaded")[1].split("\n## ")[0]   # no fields recorded: no row


# ---- checks that exist only as TEST lines (#124) ----

def tline(wm, build, run, test, outcome, column, screen="1920x1080"):
    return ("TEST wm=%s build=%s screen=%s run=%d test=%s column=%s window=main outcome=%s start=2026-12-09T00:00:00Z secs=1.0 reason="
            % (wm, build, screen, run, test, column, outcome))


def click_raw(tmp_path, cand_outcome, runs=3, result_lines=True, screen="1920x1080"):
    """A control whose click passes every run and a candidate whose click is `cand_outcome`, on marco; RESULT criteria all pass."""
    rows = []
    for b in ("base", "cand"):
        for i in range(1, runs + 1):
            if result_lines: rows.append("RESULT wm=marco build=%s screen=1920x1080 run=%d frame=1 focus=1 dx=0 dy=0 centred=1 exited=0 tol=40" % (b, i))
            rows.append(tline("marco", b, i, "test_title_menu_item_can_be_clicked", "passed" if b == "base" else cand_outcome, "click", screen))
    raw = tmp_path / "click.raw"; raw.write_text("\n".join(rows) + "\n")
    return str(raw)


def compare_raw(tmp_path, raw, minruns=10):
    out = str(tmp_path / "c.md")
    rc = report.main([raw, out, "--control", "base", "--candidates", "cand", "--minruns", str(minruns), "--registry", registry.DEFAULT_PATH])
    return rc, open(out).read()


def test_a_test_only_check_that_regresses_is_suspect_not_a_clean_pass(tmp_path, capsys):
    rc, md = compare_raw(tmp_path, click_raw(tmp_path, "failed"))
    head = md.split("## Environment")[0]
    assert "SUSPECT: %s" % report.desk("marco") in head and "game window click failed in 3 of 3 runs, control in none of 3" in head
    assert "**cand**: **PASS**" not in head and report.LAST["suspect"] == 1
    assert "FINAL: no regressions, 1 SUSPECT" in capsys.readouterr().out


def test_a_test_only_check_that_regresses_with_enough_runs_is_regressed(tmp_path):
    rc, md = compare_raw(tmp_path, click_raw(tmp_path, "failed", runs=10))
    assert rc == 1 and "REGRESSED: %s" % report.desk("marco") in md.split("## Environment")[0]


def test_a_test_only_check_that_passes_on_both_sides_is_no_regression(tmp_path):
    rc, md = compare_raw(tmp_path, click_raw(tmp_path, "passed", runs=10))
    assert rc == 0 and report.LAST["suspect"] == 0 and "REGRESSED: %s" % report.desk("marco") not in md


def test_a_run_of_only_test_lines_is_measured(tmp_path, capsys):
    raw = click_raw(tmp_path, "passed", result_lines=False)
    out = str(tmp_path / "s.md")
    report.main([raw, out, "--control", "base", "--candidates", "cand", "--minruns", "3", "--registry", registry.DEFAULT_PATH])
    assert report.LAST["measured"] == 1 and "Runs with every measured criterion passing: base 3/3 (PASS), cand 3/3 (PASS)" in open(out).read()


def test_a_failed_test_line_fails_its_run_even_when_the_result_criteria_pass(tmp_path):
    rc, md = compare_raw(tmp_path, click_raw(tmp_path, "failed"))
    assert "Runs with every measured criterion passing: base 3/3 (PASS), cand 0/3 (FAIL)" in md


def test_a_test_line_with_no_screen_goes_with_its_run(tmp_path):
    rc, md = compare_raw(tmp_path, click_raw(tmp_path, "failed", screen="-"))
    assert "SUSPECT: %s" % report.desk("marco") in md.split("## Environment")[0]
    assert sum(1 for rs in report.load(click_raw(tmp_path, "failed", screen="-"))[0].values() for _ in rs) == 6   # no extra runs


def test_each_candidate_matrix_is_labelled_and_shows_only_what_it_ran(tmp_path):
    rows = [tline(wm, b, 1, "test_title_menu_item_can_be_clicked", "passed", "click") for wm, b in
            (("marco", "base"), ("openbox", "base"), ("marco", "c1"), ("openbox", "c2"))]
    raw = tmp_path / "two.raw"; raw.write_text("\n".join(rows) + "\n")
    out = str(tmp_path / "t.md")
    report.main([str(raw), out, "--control", "base", "--candidates", "c1,c2", "--minruns", "1", "--registry", registry.DEFAULT_PATH])
    mx = open(out).read().split("## Desktop matrix")[1].split("\n## ")[0]
    parts = re.split(r"\*\*Build `(\S+)` \((.*?)\)\*\*", mx)
    titles = list(zip(parts[1::3], parts[2::3]))
    assert titles == [("base", "control"), ("c1", "candidate 1 of 2"), ("c2", "candidate 2 of 2")]
    c1, c2 = parts[6], parts[9]
    row = lambda part: [l for l in part.splitlines() if l.startswith("| Arch")]
    assert row(c1) == ["| Arch | Marco | X11 | 1/1 ✅ |"] and row(c2) == ["| Arch | Openbox | X11 | 1/1 ✅ |"]   # no rows of "not run"


def test_the_regressions_count_says_no_regressions_in_plain_words_when_there_are_none():
    # A capitalised "0 ... REGRESSED" read as an alarm in a morning summary (#108).
    assert report.regressions_line(0, "candidate cell(s)") == "no regressions"
    assert report.regressions_line(2, "candidate cell(s)") == "2 candidate cell(s) REGRESSED"


def test_desktops_not_asked_for_are_named_once_not_shown_as_not_tested_rows(tmp_path):
    # #138: every Docker desktop the run did not select showed as a row of NOT TESTED ("kwin ? (XWayland)" for kwin-xwayland-headed)
    rc, md = render(tmp_path, "matrix2-arch.raw", candidates="opt1")
    ran = set(re.findall(r"^RESULT wm=(\S+)", open(os.path.join(DATA, "matrix2-arch.raw")).read(), re.M))
    assert ran
    assert "not requested" not in md and "| kwin ?" not in md
    line = [l for l in md.splitlines() if l.startswith("- Not in this run (not asked for): ")][0]
    names = line.split(": ", 1)[1].split("; ")
    assert report.desk("weston-native") in names and len(names) == len(set(names))   # a headed twin of the same name is named once
    assert not any(report.desk(n) in names for n in ran) and "live desktop" not in line


def test_final_counts_each_cell_once_as_the_headline_does(tmp_path, capsys):
    # #138: a SUSPECT cell whose other checks NEED MORE RUNS was counted under both in FINAL, so FINAL's total passed the cells tested
    compare_raw(tmp_path, click_raw(tmp_path, "failed"))
    out = capsys.readouterr().out
    head = re.search(r"\*\*cand\*\*: \*\*[A-Z ]+\*\* \(([^)]*)\)", out).group(1)
    counts = {o: int(n) for n, o in re.findall(r"(\d+) ([A-Z][A-Z ]+[A-Z])", head)}
    assert "FINAL: no regressions, %d SUSPECT, %d NEEDS MORE RUNS" % (counts.get("SUSPECT", 0), counts.get("NEEDS MORE RUNS", 0)) in out


def test_role_note_names_the_side_and_links_the_comparison():
    """#112: the line under a single-build report's title."""
    ctl = report.role_note("rel264", "control", "rel264-vs-up266", "")
    assert ctl[0].startswith("> **One build of a comparison.** `rel264` is the **control**") and "[`rel264-vs-up266.md`](rel264-vs-up266.md)" in ctl[0]
    cand = report.role_note("up266", "candidate", "rel264-vs-up266", "rel264")
    assert "`up266` is a **candidate**, measured against the control `rel264`" in cand[0] and cand[1] == ""
    assert report.role_note("x", None, "c", "") == [] and "the comparison report" in report.role_note("x", "control", "", "")[0]


# ---- #112 first PR: wrong or misleading output ----

def _one_build_raw(tmp_path, extra=""):
    raw = tmp_path / "one.raw"
    rec = "RESULT wm=marco build=rel264 screen=1920x1080 run=%d frame=1 focus=1 dx=0 dy=0 centred=1 exited=0 tol=40 decor_plugin=none host_gtk=0\n"
    raw.write_text('PURPOSE "a check, CI #2"\n' + rec % 1 + rec % 2 + extra)
    report.set_registry(registry.load(registry.DEFAULT_PATH)[0])
    return raw


def test_a_one_build_report_has_no_comparison_sections_and_its_footer_last(tmp_path):
    raw = _one_build_raw(tmp_path)
    report.main([str(raw), str(tmp_path / "o.md"), "--control", "rel264", "--minruns", "1"])
    md = (tmp_path / "o.md").read_text()
    for gone in ("## Outcomes", "## Results per cell", "## Machine-readable outcomes", "Candidate cells", "a candidate ()"):
        assert gone not in md
    assert md.rstrip().splitlines()[-1].startswith("Generated by uitest")


def test_a_comparison_keeps_its_outcome_sections(tmp_path):
    rc, md = render(tmp_path, "matrix3-debian.raw")
    assert "## Outcomes" in md and "## Results per cell" in md and "## Machine-readable outcomes" in md
    assert md.rstrip().splitlines()[-1].startswith("Generated by uitest")


def test_decorations_that_are_the_same_everywhere_are_one_sentence(tmp_path):
    raw = _one_build_raw(tmp_path, "RESULT wm=openbox build=rel264 screen=1920x1080 run=1 frame=1 focus=1 dx=0 dy=0 centred=1 exited=0 tol=40 "
                                   "decor_plugin=none host_gtk=0\n")
    report.main([str(raw), str(tmp_path / "o.md"), "--control", "rel264", "--minruns", "1"])
    sec = (tmp_path / "o.md").read_text().split("## Window decorations loaded")[1].split("\n## ")[0]
    assert "In all 2 environment/build pairs, in every run" in sec and "plugin `none`" in sec and "| marco" not in sec


def test_one_builds_row_per_build_when_sets_were_joined_by_cell(tmp_path):
    b = 'BUILD {"label": "rel264", "file": "O.AppImage", "sha256": "c423f330c2e1", "note": ""}\n'
    raw = _one_build_raw(tmp_path, b + b + b)
    report.main([str(raw), str(tmp_path / "o.md"), "--control", "rel264", "--minruns", "1"])
    assert (tmp_path / "o.md").read_text().count("| rel264 | O.AppImage |") == 1


def test_bare_fork_issue_numbers_become_links_naming_the_repo():
    lines = ["## Purpose", "", "Overnight run, CI #2 (#128)", "## Desktop matrix", "¹ Splash has a title bar (#98). ([OoliteProject/oolite#793](https://x))",
             "```", "== env #5", "```", "see `#7` and docs/x.md#3"]
    out = report.full_refs(lines)
    assert out[2] == "Overnight run, CI #2 (#128)"                       # the runner's own words stay as written
    assert "([stickleprojects/oolite#98](https://github.com/stickleprojects/oolite/issues/98))" in out[4]
    assert "[OoliteProject/oolite#793](https://x)" in out[4] and out[4].count("issues/") == 1
    assert out[6] == "== env #5" and out[8] == "see `#7` and docs/x.md#3"   # code and anchors untouched


# ---- #112: the summary first, then the matrix, then the evidence

def test_one_build_report_leads_with_what_failed_and_says_no_regression_can_be_stated(tmp_path):
    rc, md = render(tmp_path, "rel264-3-desktops.raw", control="rel264")
    assert md.startswith("# UI test report: `rel264` on 3 desktops\n")
    assert "Run started 2026-12-09 21:00, 1 runs per desktop, at 1920x1080, framework uitest 1.77.1a-3286-g68458058b-dirty." in md
    order = [md.index(h) for h in ("## Purpose", "## Summary", "## Desktop matrix", "## Evidence", "## Verdict detail")]
    assert order == sorted(order)
    summary = md.split("## Summary")[1].split("\n## ")[0]
    assert re.search(r"\*\*`rel264`:\*\* \d+ of 3 desktops pass every check\.", summary)
    assert "**Regressions:** none can be stated. This run tested one build" in summary and "**Scope:** " in summary
    assert "## Outcomes" not in md and "Regressions and fixes" not in md


def test_comparison_summary_counts_each_candidate_by_verdict_regressed_always_shown(tmp_path):
    rc, md = render(tmp_path, "matrix2-arch.raw", candidates="opt1")
    assert md.startswith("# UI test report: `opt1` against `base` on 2 desktops\n")   # RESULT lines only: no matrix, desktops from the cells
    summary = md.split("## Summary")[1].split("\n## ")[0]
    assert "| `opt1` against `base` | Desktops | Where |" in summary and "| 🔴 REGRESSED | 0 |  |" in summary
    fixed = [l for l in summary.splitlines() if l.startswith("| 🟢 FIXED |")][0]
    assert "| 1 |" in fixed and "Marco" in fixed and "title bar" in fixed            # which desktop, and which check changed
    assert "## Outcomes" in md


def test_a_control_with_no_runs_says_so_and_names_the_labels(tmp_path):
    rc, md = render(tmp_path, "rel264-3-desktops.raw", control="base")
    assert md.startswith("# UI test report: `rel264` on 3 desktops\n")
    rc, md = render(tmp_path, "matrix2-arch.raw", control="nosuch", candidates="opt1")
    assert "The control `nosuch` has no runs in this file" in md and "`--control LABEL`, one of: stock, base, opt1" in md
    assert "against `nosuch`" not in md.split("\n")[0]


def test_failure_rows_sort_failed_known_and_flaky_and_group_desktops(monkeypatch):
    from oolite_ui_test_framework import matrix
    from oolite_ui_test_framework.markers import Column
    row = lambda env, wm, cells: matrix.Row("Arch", wm, "Wayland", env, cells)
    rows = [row("a", "Mutter 51", {Column.SPLASH_NO_TITLE_BAR: matrix.Cell(matrix.FAIL, 0, 3), Column.CLICK: matrix.Cell(matrix.FAIL, 2, 3)}),
            row("b", "Weston 15", {Column.SPLASH_NO_TITLE_BAR: matrix.Cell(matrix.FAIL, 0, 3), Column.KEYS: matrix.Cell(matrix.FAIL, 0, 3),
                                   Column.CLICK: matrix.Cell(matrix.PASS, 3, 3)})]
    known = [{"envs": ["a", "b"], "columns": (Column.SPLASH_NO_TITLE_BAR,), "link": "https://github.com/OoliteProject/oolite/issues/793", "note": "n"}]
    got = report.failure_rows(rows, known)
    assert [(k, c) for k, c, _, _, _ in got] == [("failed", Column.KEYS), ("known bug", Column.SPLASH_NO_TITLE_BAR), ("flaky", Column.CLICK)]
    assert got[1][2] == ["Arch · Mutter 51 · Wayland", "Arch · Weston 15 · Wayland"] and report.runs_text(got[1][3]) == "0/3 each"
    assert got[1][4].endswith("/793") and got[0][4] == ""
    assert report.issue_ref(got[1][4]) == "[OoliteProject/oolite#793](https://github.com/OoliteProject/oolite/issues/793)"
    assert report.runs_text([(2, 3), (1, 3)]) == "2/3, 1/3" and report.runs_text([(2, 3)]) == "2/3"


def test_evidence_gives_the_command_the_files_and_how_to_render_again(tmp_path):
    raw = tmp_path / "ev.raw"
    raw.write_text(open(os.path.join(DATA, "rel264-3-desktops.raw")).read())
    (tmp_path / "ev.logs").mkdir(); (tmp_path / "ev-env.txt").write_text("x")
    out = str(tmp_path / "ev.md")
    report.main([str(raw), out, "--control", "rel264", "--registry", registry.DEFAULT_PATH])
    ev = open(out).read().split("## Evidence")[1].split("\n## ")[0]
    assert "| rel264 | Oolite-1.93.1-264-deployment-x86_64.AppImage | c423f330c2e1 |" in ev                 # alone: no '(control)'
    assert "./uitest.py rel264:Oolite-1.93.1-264-deployment-x86_64.AppImage --env openbox,kwin-xwayland,mutter-xwayland " \
           "--screens 1920x1080 --runs 1 --toggle --desc" in ev
    assert "`./uitest.py --report-only ev.raw`" in ev
    assert "[`ev.raw`](ev.raw) raw results" in ev and "[`ev.logs`](ev.logs) logs" in ev and "[`ev-env.txt`](ev-env.txt)" in ev
    assert "ev.shots" not in ev                                                                              # only files that exist


def test_reproduce_puts_the_control_first_and_splits_sets_run_differently():
    s = lambda label, runs: {"label": label, "file": label + ".AppImage", "envs": ["openbox"], "screens": ["1920x1080"], "runs": runs, "toggle": False}
    assert report.reproduce([s("new", 3), s("old", 3)], "old") == [
        './uitest.py old:old.AppImage new:new.AppImage --env openbox --screens 1920x1080 --runs 3 --desc "what the run is for"']
    assert len(report.reproduce([s("new", 3), s("old", 10)], "old")) == 2


# ---- #151: a column's TEST lines are judged even where RESULT criteria judge the column too

def _f12_raw(tmp_path, f12_fails, centred_fails=()):
    """10 runs of base and cand on marco: every RESULT criterion passes (t_* included); test_f12_toggle fails in the builds named in
    f12_fails, and test_game_window_centred in those named in centred_fails."""
    L = []
    for b in ("base", "cand"):
        for i in range(1, 11):
            L.append("RESULT wm=marco build=%s screen=1920x1080 run=%d frame=1 focus=1 dx=0 dy=0 centred=1 exited=0 tol=40 "
                     "t_frame=1 t_focus=1 t_centred=1 t_dx=0 t_ok=1" % (b, i))
            L.append("TEST wm=marco build=%s screen=1920x1080 run=%d test=test_f12_toggle column=f12 window=main outcome=%s start=NA secs=1 reason=%s"
                     % ((b, i) + (("failed", "window stayed full screen") if b in f12_fails else ("passed", ""))))
            L.append("TEST wm=marco build=%s screen=1920x1080 run=%d test=test_game_window_centred column=game_centred window=main outcome=%s start=NA secs=1 reason="
                     % (b, i, "failed" if b in centred_fails else "passed"))
    raw = tmp_path / "f12.raw"; raw.write_text("\n".join(L) + "\n")
    return str(raw)


def test_f12_test_fixed_behind_passing_toggle_criteria_is_fixed(tmp_path):
    out = str(tmp_path / "o.md")
    assert report.main([_f12_raw(tmp_path, ("base",)), out, "--control", "base", "--candidates", "cand", "--minruns", "10"]) == 0
    md = open(out).read()
    cov = [l for l in md.split("## Coverage")[1].splitlines() if l.startswith("| %s |" % report.desk("marco"))][0]
    assert cov.split(" | ")[-2] == "FIXED"                                                      # the f12_toggle column, not WORKS
    fixed = [l for l in md.split("## Summary")[1].splitlines() if l.startswith("| 🟢 FIXED |")][0]
    assert "game window F12" in fixed and "| 1 |" in fixed


def test_f12_test_failing_only_in_the_candidate_is_regressed(tmp_path):
    out = str(tmp_path / "o.md")
    assert report.main([_f12_raw(tmp_path, ("cand",)), out, "--control", "base", "--candidates", "cand", "--minruns", "10"]) == 1
    assert "| 🔴 REGRESSED | 1 | " in open(out).read()


def test_centring_keeps_the_verdict_of_its_re_judged_criteria(tmp_path):
    """The report re-judges centring from the recorded geometry with --tol; a TEST line judged with the run's tolerance does not override it."""
    out = str(tmp_path / "o.md")
    assert report.main([_f12_raw(tmp_path, (), ("cand",)), out, "--control", "base", "--candidates", "cand", "--minruns", "10"]) == 0
    assert "REGRESSED | 0 |" in open(out).read()


def test_one_desktop_has_one_name_in_every_section(tmp_path):
    """#112: the report named one desktop three ways (`GNOME 50.1 | Wayland`, `gnome-wayland-native`, `gnome 50.1 (Wayland native,
    Ubuntu 26.04)`). Now every section uses 'OS · window manager version · session', as the desktop matrix's columns read."""
    rc, md = render(tmp_path, "matrix2-arch.raw", candidates="opt1")
    name = report.desk("marco")
    assert name.startswith("Arch · Marco") and name.endswith(" · X11")
    for sec in ("## Coverage", "## Verdict detail", "## Runs with every", "## Results per cell", "## Machine-readable"):
        assert name in md.split(sec)[1].split("\n## ")[0], sec
    assert "| marco |" not in md and "marco 1.29.0 (X11)" not in md and "WM / compositor" not in md


def test_criteria_are_named_as_the_matrix_names_their_checks():
    assert report.crit_name("splash_bare") == "splash no title bar" and report.crit_name("frame") == "game window title bar"
    assert report.crit_name("t_focus") == "focus after F12" and report.crit_name("game window click") == "game window click"


def test_what_failed_keeps_only_the_failing_desktops_and_checks(tmp_path):
    """#112 mock-up B: the matrix cut down to the desktops and checks with a failure, then one line naming the desktops that passed."""
    t = "TEST wm=%s build=b screen=1920x1080 run=%d test=%s outcome=%s start=NA secs=1 reason=\n"
    raw = tmp_path / "f.raw"
    raw.write_text("".join(t % (wm, n, test, "failed" if (wm, test, n) == ("marco", "test_title_menu_item_can_be_clicked", 1) else "passed")
                           for wm in ("marco", "openbox") for n in (1, 2) for test in ("test_has_frame", "test_title_menu_item_can_be_clicked")))
    out = str(tmp_path / "f.md"); report.main([str(raw), out, "--control", "b", "--minruns", "2", "--registry", registry.DEFAULT_PATH])
    md = open(out).read()
    assert md.index("## Summary") < md.index("## What failed") < md.index("## Desktop matrix")
    sec = md.split("## What failed")[1].split("\n## ")[0]
    assert "| Desktop | game window click |" in sec and "title bar" not in sec          # only the failing check
    assert "| %s | 1/2 ❌ |" % report.desk("marco") in sec
    assert "**Passed every check (1):** %s." % report.desk("openbox") in sec


def test_what_failed_says_so_when_nothing_failed(tmp_path):
    rc, md = render(tmp_path, "rel264-3-desktops.raw", control="rel264")
    sec = md.split("## What failed")[1].split("\n## ")[0]
    assert "No check failed." in sec and "**Passed every check (3):** " in sec and "| Desktop |" not in sec


def test_source_text_links_a_recorded_source_and_says_when_none_was_recorded():
    report.META["sets"] = [{"label": "a", "app": "/x/a.AppImage"}]
    assert report.source_text({"label": "a", "source": {"text": "run 5 of o/r", "url": "https://github.com/o/r/actions/runs/5"}}) == \
        "[run 5 of o/r](https://github.com/o/r/actions/runs/5)"
    assert report.source_text({"label": "a", "source": {"text": "https://x/a.AppImage", "url": "https://x/a.AppImage"}}) == "https://x/a.AppImage"
    assert report.source_text({"label": "a"}) == "not recorded"                    # the SET line's local path is not shown
    assert report.source_text({"label": "b"}) == "not recorded"
    report.META["sets"] = []
