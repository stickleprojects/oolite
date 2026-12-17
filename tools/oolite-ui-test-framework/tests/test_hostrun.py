"""hostrun (the `uitest` command): options, test selection, report names and exit codes. Docker is replaced by recorded RESULT lines
(fake_cells) and monkeypatched helpers; files go to tmp_path. No Docker or game."""
import os
import re
import subprocess

import pytest

from oolite_ui_test_framework import hostrun


def app(tmp_path):
    a = tmp_path / "Oolite.AppImage"; a.write_text("x"); return a


def lines(build, n, fails_frame=0, fails_focus=0):
    return ["RESULT wm=marco build=%s screen=3840x1080 run=%d frame=%d focus=%d dx=0 dy=0 centred=1 exited=0 tol=40"
            % (build, i, 0 if i <= fails_frame else 1, 0 if i <= fails_focus else 1) for i in range(1, n + 1)]


def fake_cells(monkeypatch, base, cand, runs=10):
    """Replace the Docker part with recorded RESULT lines; docker is 'available'."""
    monkeypatch.setattr(hostrun, "docker_state", lambda: (True, ""))
    def cells(self, names, screens):   # each Runner tests one build: it records only that build's lines
        for ln in lines(self.label, runs, *(base if self.label == "base" else cand)): self.add(ln)
    monkeypatch.setattr(hostrun.Runner, "docker_cells", cells)


def run(tmp_path, *extra):
    a = app(tmp_path)
    return hostrun.main(["base:%s" % a, "new:%s" % a, "--env", "marco", "--out", str(tmp_path / "res"), "--minruns", "10", "--desc", "unit test"] + list(extra))


def test_exit_pass(tmp_path, monkeypatch, capsys):
    fake_cells(monkeypatch, (0, 0), (0, 0)); assert run(tmp_path) == 0
    assert capsys.readouterr().out.strip().splitlines()[-1].startswith("PASS (only what 'What a pass covers' lists)  report: ")



def test_exit_fail_on_regression(tmp_path, monkeypatch):
    fake_cells(monkeypatch, (0, 0), (6, 0)); assert run(tmp_path) == 1


def test_suspect_passes_unless_strict(tmp_path, monkeypatch):
    fake_cells(monkeypatch, (0, 0), (2, 0), runs=3)      # fails where control passes, too few runs: SUSPECT
    assert run(tmp_path) == 0
    assert run(tmp_path, "--strict") == 1


def test_still_broken_fails_only_when_strict(tmp_path, monkeypatch):
    fake_cells(monkeypatch, (10, 0), (10, 0)); assert run(tmp_path) == 0 and run(tmp_path, "--strict") == 1


def test_quiet_prints_only_pass_or_fail(tmp_path, monkeypatch, capsys):
    fake_cells(monkeypatch, (0, 0), (0, 0)); assert run(tmp_path, "-q") == 0
    assert capsys.readouterr().out == "PASS\n"
    fake_cells(monkeypatch, (0, 0), (6, 0)); assert run(tmp_path, "--quiet") == 1
    assert capsys.readouterr().out == "FAIL\n"


def test_generated_report_name_and_files(tmp_path, monkeypatch):
    fake_cells(monkeypatch, (0, 0), (0, 0)); run(tmp_path, "-q")
    md = sorted(p.name for p in (tmp_path / "res").iterdir() if p.suffix == ".md")
    cmp = [m for m in md if re.fullmatch(r"uitest-\d{8}-\d{6}-new\.md", m)]
    assert len(md) == 3 and len(cmp) == 1, md      # the comparison, plus one result set per build
    stem = (tmp_path / "res" / cmp[0]).with_suffix("")
    assert sorted(set(md) - set(cmp)) == [stem.name + "-base.md", stem.name + "-new.md"]
    assert stem.with_suffix(".raw").exists() and (stem.parent / (stem.name + "-env.txt")).exists()


def test_report_option_sets_the_stem(tmp_path, monkeypatch):
    fake_cells(monkeypatch, (0, 0), (0, 0)); target = tmp_path / "mine" / "run1.md"
    assert run(tmp_path, "--report", str(target), "-q") == 0
    assert target.exists() and (tmp_path / "mine" / "run1.raw").exists() and (tmp_path / "mine" / "run1-env.txt").exists()


def test_no_docker_with_docker_envs_is_exit_2_but_report_written(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(hostrun, "docker_state", lambda: (False, "docker missing"))
    assert run(tmp_path, "-q") == 2
    cap = capsys.readouterr()
    assert cap.out == "" and "docker missing" in cap.err
    md = next((tmp_path / "res").glob("*-base.md")).read_text()
    assert "docker missing" in md and "**NOT TESTED**" in md


def test_nothing_measured_is_exit_2(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(hostrun, "docker_state", lambda: (True, ""))
    monkeypatch.setattr(hostrun.Runner, "docker_cells", lambda self, n, s: None)
    assert run(tmp_path, "-q") == 2 and "nothing was measured" in capsys.readouterr().err


def run_single(tmp_path, monkeypatch, fails_frame):
    monkeypatch.setattr(hostrun, "docker_state", lambda: (True, ""))
    monkeypatch.setattr(hostrun.Runner, "docker_cells", lambda self, n, s: [self.add(l) for l in lines("only", 3, fails_frame)])
    return hostrun.main(["only:%s" % app(tmp_path), "--env", "marco", "--out", str(tmp_path / "res"), "--minruns", "3", "--desc", "unit test"])


def test_single_build_passes_without_a_candidate(tmp_path, monkeypatch, capsys):
    assert run_single(tmp_path, monkeypatch, 0) == 0
    out = capsys.readouterr().out
    assert "Result: 3 passed" in out and "(control)" not in out


def test_single_build_with_a_failing_test_that_is_not_a_criterion_exits_1(tmp_path, monkeypatch, capsys):
    def cells(self, n, s):
        for l in lines("only", 3): self.add(l)
        self.add("TEST wm=marco build=only run=1 test=test_f12_toggle outcome=failed reason=F12 did not change the window size")
    monkeypatch.setattr(hostrun, "docker_state", lambda: (True, ""))
    monkeypatch.setattr(hostrun.Runner, "docker_cells", cells)
    assert hostrun.main(["only:%s" % app(tmp_path), "--env", "marco", "--out", str(tmp_path / "res"), "--minruns", "3", "--desc", "unit test"]) == 1
    assert "FAILED TESTS: test_f12_toggle (marco)" in capsys.readouterr().out


def test_single_build_failures_exit_1(tmp_path, monkeypatch):
    assert run_single(tmp_path, monkeypatch, 2) == 1


def test_bad_appimage_is_exit_2_on_stderr_only(tmp_path, capsys):
    assert hostrun.main(["base:/nonexistent.AppImage", "-q", "--out", str(tmp_path), "--desc", "unit test"]) == 2
    c = capsys.readouterr(); assert c.out == "" and "not found" in c.err


def test_bad_arguments_exit_2(tmp_path):
    with pytest.raises(SystemExit) as e:
        hostrun.main(["--no-such-flag"])
    assert e.value.code == 2
    assert hostrun.main([]) == 2


def test_purpose_and_build_notes_in_report_raw_and_env(tmp_path, monkeypatch):
    fake_cells(monkeypatch, (0, 0), (0, 0)); a = app(tmp_path)
    rc = hostrun.main(["base:%s" % a, "new:%s" % a, "--env", "marco", "--out", str(tmp_path / "res"), "--name", "cmp", "-q", "--desc", "opt1: bordered window from creation",
                       "--note", "base=unmodified 1.93.1-229", "--note", "new=opt1 + bordered"])
    res = tmp_path / "res"; md = (res / "cmp.md").read_text(); raw = (res / "cmp.raw").read_text(); env = (res / "cmp-env.txt").read_text()
    assert md.index("## Purpose") < md.index("## Summary") and "opt1: bordered window from creation" in md
    assert "| base (control) | Oolite.AppImage |" in md and "unmodified 1.93.1-229" in md and "opt1 + bordered" in md
    assert "PURPOSE " in raw and raw.count("BUILD ") == 2 and "purpose: opt1: bordered window from creation" in env
    assert re.search(r"\| [0-9a-f]{12} \|", md)


def test_desc_is_required_and_desc_file_works(tmp_path, monkeypatch, capsys):
    fake_cells(monkeypatch, (0, 0), (0, 0)); a = app(tmp_path)
    assert hostrun.main(["base:%s" % a, "--env", "marco", "--out", str(tmp_path / "res")]) == 2
    assert "--desc" in capsys.readouterr().err and not (tmp_path / "res").exists()
    assert hostrun.main(["base:%s" % a, "--env", "marco", "--out", str(tmp_path / "res"), "--desc", "  "]) == 2
    f = tmp_path / "d.md"; f.write_text("Longer **markdown** purpose\n\n- point")
    hostrun.main(["base:%s" % a, "new:%s" % a, "--env", "marco", "--out", str(tmp_path / "res"), "-q", "--desc-file", str(f), "--report", str(tmp_path / "x.md")])
    assert "Longer **markdown** purpose" in (tmp_path / "x.md").read_text()


def test_note_for_unknown_label_is_exit_2(tmp_path, monkeypatch, capsys):
    fake_cells(monkeypatch, (0, 0), (0, 0))
    assert run(tmp_path, "-q", "--note", "nope=x") == 2 and "unknown label" in capsys.readouterr().err


def test_test_selector():
    assert hostrun.test_selector("") == ""
    assert hostrun.test_selector("has_frame, test_gets_focus") == "test_has_frame or test_gets_focus"


def test_tests_option_becomes_a_k_expression(tmp_path):
    a = app(tmp_path)
    r = hostrun.Runner(hostrun.build_parser().parse_args(["x:%s" % a, "--tests", "has_frame,gets_focus", "--out", str(tmp_path)]), ("x", str(a)))
    c = r.pytest_args("marco", "3840x1080", "p.raw", "/app/a")
    assert c[c.index("-k") + 1] == "test_has_frame or test_gets_focus"
    assert "--ui-app=/app/a" in c and "--ui-label=x" in c and sum(1 for x in c if x.startswith("--ui-app")) == 1   # one build per pytest
    assert "PARTIAL RUN" in r.read_purpose()
    r2 = hostrun.Runner(hostrun.build_parser().parse_args(["x:%s" % a, "--out", str(tmp_path)]), ("x", str(a)))
    assert "-k" not in r2.pytest_args("marco", "3840x1080", "p.raw", "/app/a")


def test_columns_and_windows_pass_through_to_pytest_and_all_columns_to_the_report(tmp_path, monkeypatch):
    a = app(tmp_path)
    r = hostrun.Runner(hostrun.build_parser().parse_args(["x:%s" % a, "--columns", "F12,KEYS", "--windows", "splash", "--all-columns",
                                                          "--out", str(tmp_path)]), ("x", str(a)))
    c = r.pytest_args("marco", "3840x1080", "p.raw", "/app/a")
    assert c[c.index("--ui-column") + 1] == "F12,KEYS" and c[c.index("--ui-window") + 1] == "splash"
    got = []
    monkeypatch.setattr(hostrun.report, "main", lambda argv: got.append(argv) or 0)
    r.report()
    assert "--all-columns" in got[0]
    r2 = hostrun.Runner(hostrun.build_parser().parse_args(["x:%s" % a, "--out", str(tmp_path)]), ("x", str(a)))
    assert "--ui-column" not in r2.pytest_args("marco", "3840x1080", "p.raw", "/app/a")


def test_failed_tests_reads_old_and_new_test_lines(tmp_path):
    raw = tmp_path / "r.raw"
    raw.write_text("TEST wm=marco build=b run=1 test=test_a outcome=failed start=NA secs=1 reason=x\n"
                   "TEST wm=kwin build=b run=1 test=test_b column=f12 window=main outcome=failed start=NA secs=1 reason=outcome=passed\n"
                   "TEST wm=kwin build=b run=1 test=test_c column=f12 window=- outcome=passed start=NA secs=1 reason=outcome=failed\n")
    assert hostrun.failed_tests(str(raw)) == ["test_a (marco)", "test_b (kwin)"]


def test_uitest_tests_lists_the_game_tests_through_pytest(monkeypatch):
    seen = []
    rc = hostrun.list_tests(["--ui-column", "F12"], run=lambda cmd, env: seen.append((cmd, env)) or subprocess.CompletedProcess(cmd, 0))
    cmd, env = seen[0]
    assert rc == 0 and "--collect-only" in cmd and "--ui-list" in cmd and cmd[-2:] == ["--ui-column", "F12"] and hostrun.GAME_TESTS in cmd
    assert env["PYTHONPATH"].startswith(os.path.join(hostrun.PKG, "src"))


def single_set(tmp_path, monkeypatch, label, fails_frame, runs=10):
    """`uitest run LABEL:APP` with recorded lines -> the result set's stem."""
    monkeypatch.setattr(hostrun, "docker_state", lambda: (True, ""))
    monkeypatch.setattr(hostrun.Runner, "docker_cells", lambda self, n, s: [self.add(l) for l in lines(self.label, runs, fails_frame)])
    hostrun.main(["run", "%s:%s" % (label, app(tmp_path)), "--env", "marco", "--out", str(tmp_path / "res"), "--name", label, "--desc", "unit test", "-q"])
    return str(tmp_path / "res" / label)


def test_run_writes_a_self_describing_set_with_no_control_or_candidate(tmp_path, monkeypatch):
    import json
    raw = open(single_set(tmp_path, monkeypatch, "base", 0) + ".raw").read()
    head = json.loads(next(l for l in raw.splitlines() if l.startswith("SET "))[4:])
    assert head["label"] == "base" and head["app"].endswith("Oolite.AppImage") and head["envs"] == ["marco"] and head["built"] and head["uitest_version"]
    assert "control" not in raw.lower() and "candidate" not in raw.lower()


def test_run_takes_exactly_one_build(tmp_path, capsys):
    a = app(tmp_path)
    assert hostrun.main(["run", "a:%s" % a, "b:%s" % a, "--desc", "x"]) == 2 and "exactly one" in capsys.readouterr().err


def test_compare_of_separate_runs_gives_the_combined_runs_verdict(tmp_path, monkeypatch):
    from oolite_ui_test_framework import report
    base = single_set(tmp_path, monkeypatch, "base", 0); new = single_set(tmp_path, monkeypatch, "new", 8)
    assert hostrun.main(["compare", "--control", base, "--candidate", new + ".raw", "--report", str(tmp_path / "cmp.md"), "-q"]) == 1   # REGRESSED
    separate = dict(report.LAST)
    fake_cells(monkeypatch, (0, 0), (8, 0)); run(tmp_path, "--report", str(tmp_path / "both.md"), "-q")
    assert {k: separate[k] for k in ("regressed", "measured")} == {k: report.LAST[k] for k in ("regressed", "measured")} and separate["regressed"]
    assert "REGRESSED" in (tmp_path / "cmp.md").read_text()


def test_compare_refuses_a_multi_build_raw_and_duplicate_labels(tmp_path, monkeypatch, capsys):
    base = single_set(tmp_path, monkeypatch, "base", 0)
    mixed = tmp_path / "mixed.raw"; mixed.write_text('BUILD {"label": "a"}\nBUILD {"label": "b"}\n')
    assert hostrun.main(["compare", "--control", base, "--candidate", str(mixed)]) == 2 and "not a single-build result set" in capsys.readouterr().err
    assert hostrun.main(["compare", "--control", base, "--candidate", base]) == 2 and "same build label" in capsys.readouterr().err


def test_quick_is_one_run_one_screen_and_two_tests(tmp_path, monkeypatch):
    seen = {}
    monkeypatch.setattr(hostrun, "docker_state", lambda: (True, ""))
    def cells(self, names, screens):
        seen.update(runs=self.a.runs, screens=screens, tests=self.a.tests, minruns=self.a.minruns)
        for ln in lines("base", 1) + lines("new", 1): self.add(ln)
    monkeypatch.setattr(hostrun.Runner, "docker_cells", cells)
    a = app(tmp_path)
    hostrun.main(["base:%s" % a, "new:%s" % a, "--env", "marco", "--screens", "3840x1080,1920x1080", "--quick", "--out", str(tmp_path / "res"), "--desc", "unit test"])
    assert seen == {"runs": 1, "screens": ["3840x1080"], "tests": hostrun.QUICK_TESTS, "minruns": 1}


def test_headed_args_share_only_the_host_x_socket_the_cookie_and_the_gpu():
    ok = lambda p: True
    args, why = hostrun.headed_args({"DISPLAY": ":0.0", "XAUTHORITY": "/home/k/.Xauthority"}, exists=ok, hostname=lambda: "box")
    assert why == "" and args[:4] == ["--device", "/dev/dri", "--hostname", "box"]
    assert "/tmp/.X11-unix/X0:/tmp/.X11-unix/X0" in args and "UITEST_HOST_DISPLAY=:0" in args and "/home/k/.Xauthority:/tmp/hostxauth:ro" in args
    assert hostrun.headed_args({"DISPLAY": "remote:10.0"}, exists=ok)[1]
    assert hostrun.headed_args({"DISPLAY": ":0"}, exists=lambda p: p != "/dev/dri")[1]


def test_container_output_is_given_back_to_the_host_user(tmp_path):
    cmd = hostrun.give_back_output("my run", uid=1000, gid=1001)
    assert cmd[:2] == ["sh", "-c"] and cmd[3] == "sh"
    assert 'dbus-run-session -- "$@"' in cmd[2] and "chown -R 1000:1001 /out/'my run'.*" in cmd[2] and cmd[2].endswith("exit $rc")
    # the wrapper keeps pytest's exit code and chowns only this run's output
    out = tmp_path / "out"; out.mkdir(); (out / "my run.logs").mkdir()
    script = cmd[2].replace("dbus-run-session -- ", "").replace("/out/", str(out) + "/").replace("chown -R 1000:1001", "touch -c")
    assert subprocess.run(["sh", "-c", script, "sh", "sh", "-c", "exit 1"]).returncode == 1


def test_device_args_pass_only_the_declared_devices_the_host_has():
    e = lambda d: type("E", (), {"devices": d})()
    assert hostrun.device_args(e(["/dev/udmabuf"]), exists=lambda p: True) == ["--device", "/dev/udmabuf"]
    assert hostrun.device_args(e(["/dev/udmabuf"]), exists=lambda p: False) == [] and hostrun.device_args(e([])) == []


def test_driver_imports_without_pytest_or_pillow():
    """#78: `uitest` runs on the host with only python3 and docker (CI runs it with the runner's bare python3), so importing
    hostrun must not pull in pytest or Pillow. preconditions.py used to import pytest at the top, and every CI job failed."""
    import os
    import sys
    src = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
    code = ("import builtins, sys\n"
            "real = builtins.__import__\n"
            "def guard(name, *a, **k):\n"
            "    if name.split('.')[0] in ('pytest', '_pytest', 'PIL'): raise ModuleNotFoundError(name)\n"
            "    return real(name, *a, **k)\n"
            "builtins.__import__ = guard\n"
            "sys.path.insert(0, %r)\n"
            "from oolite_ui_test_framework import hostrun\n" % src)
    r = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr


def test_tests_names_must_exist(tmp_path, capsys):
    """#94: a --tests name that matches no test (a typo, or a test renamed since) was dropped by pytest -k without a word."""
    d = tmp_path / "ui"; d.mkdir()
    (d / "test_a.py").write_text("def test_has_frame(x):\n    pass\n\ndef helper():\n    pass\n")
    assert hostrun.unknown_tests("has_frame,test_has_frame", str(d)) == []
    assert hostrun.unknown_tests("has_frame,splash_has_no_frame", str(d)) == ["test_splash_has_no_frame"]
    assert hostrun.main(["run", "x:/nonexistent.AppImage", "--tests", "no_such_test"]) == hostrun.EXIT_ERROR
    err = capsys.readouterr().err
    assert "no test called test_no_such_test" in err and "splash_has_no_title_bar" in err      # names the real tests


def test_an_appimage_folder_other_users_cannot_read_is_refused_before_docker_starts(tmp_path, capsys):
    """Run 2 (#98): the folder held an extracted AppImage tree (mode 700); the GNOME stages copy the folder as another user and every
    test there failed with a bare PermissionError. uitest now refuses it at once, naming the entry and the fix."""
    app = tmp_path / "Oolite.AppImage"; app.write_bytes(b"\x7fELF"); app.chmod(0o755)
    (tmp_path / "GameData").mkdir(); (tmp_path / "GameData" / "x.plist").write_text("{}")
    assert hostrun.parse_build("b:%s" % app)[0] == "b"                       # a readable folder is fine
    (tmp_path / "root").mkdir(); (tmp_path / "root").chmod(0o700)
    (tmp_path / "other.AppImage").write_text(""); (tmp_path / "other.AppImage").chmod(0o600)   # other AppImages are never copied
    assert hostrun.private_entries(str(tmp_path)) == ["root/"]
    with pytest.raises(SystemExit):
        hostrun.parse_build("b:%s" % app)
    err = capsys.readouterr()
    assert "root/" in err.out + err.err and "folder of its own" in err.out + err.err


def test_compare_with_a_suspect_cell_ends_not_proven_not_pass(capsys):
    assert hostrun.finish(hostrun.EXIT_PASS, "r.md", False, hostrun.unproven({"suspect": 1, "more_runs": 2})) == hostrun.EXIT_PASS
    last = capsys.readouterr().out
    assert last.startswith("NOT PROVEN (1 SUSPECT") and "PASS (" not in last
    hostrun.finish(hostrun.EXIT_PASS, "r.md", True, hostrun.unproven({"suspect": 1}))
    assert capsys.readouterr().out == "NOT PROVEN\n"


def test_cells_that_only_need_more_runs_still_end_pass(capsys):
    hostrun.finish(hostrun.EXIT_PASS, "r.md", False, hostrun.unproven({"suspect": 0, "more_runs": 5}))
    assert capsys.readouterr().out.startswith("PASS (only what")


def test_each_builds_own_report_says_its_side_of_the_comparison(tmp_path, monkeypatch):
    """#112: someone opening the control's own report sees its failures; its first line says they are the baseline and where the
    comparison is. The candidate's report names its control, and neither calls the candidate '(control)'."""
    fake_cells(monkeypatch, (0, 0), (0, 0)); a = app(tmp_path)
    hostrun.main(["base:%s" % a, "new:%s" % a, "--env", "marco", "--out", str(tmp_path / "res"), "--name", "cmp", "-q", "--desc", "d"])
    res = tmp_path / "res"
    ctl = (res / "cmp-base.md").read_text(); cand = (res / "cmp-new.md").read_text(); both = (res / "cmp.md").read_text()
    first = lambda md: md.split("\n")[2]
    assert "`base` is the **control**" in first(ctl) and "not new problems" in first(ctl) and "[`cmp.md`](cmp.md)" in first(ctl)
    assert "`new` is a **candidate**, measured against the control `base`" in first(cand) and "[`cmp.md`](cmp.md)" in first(cand)
    assert "| base (control) |" in ctl and "| new (candidate) |" in cand and "(control)" not in cand.split("## Verdict detail")[0]
    assert "One build of a comparison" not in both and "| base (control) |" in both


def test_a_build_run_alone_has_no_role_line_and_is_nobodys_control(tmp_path, monkeypatch):
    fake_cells(monkeypatch, (0, 0), (0, 0)); a = app(tmp_path)
    hostrun.main(["solo:%s" % a, "--env", "marco", "--out", str(tmp_path / "res"), "--name", "one", "-q", "--desc", "d"])
    md = (tmp_path / "res" / "one.md").read_text()
    assert "One build of a comparison" not in md and "| solo | Oolite.AppImage |" in md


def test_report_only_takes_the_one_build_in_the_raw_as_control(tmp_path, capsys):
    """#69: the live run said '1 passed, 1 failed'; --report-only on the same raw said 'Result: 0 passed', looking for a build called base."""
    raw = tmp_path / "r.raw"
    ok = "RESULT wm=marco build=rel264 screen=1920x1080 run=1 frame=1 focus=1 dx=0 dy=0 centred=1 exited=0 tol=40\n"
    raw.write_text(ok + ok.replace("run=1", "run=2").replace("frame=1", "frame=0"))
    hostrun.main(["--report-only", str(raw)])
    assert "Result: 1 passed, 1 failed" in capsys.readouterr().out
    assert hostrun.only_label(str(raw)) == "rel264" and hostrun.only_label(str(tmp_path / "missing.raw")) is None
    raw.write_text(ok + ok.replace("rel264", "up266")); assert hostrun.only_label(str(raw)) is None


def test_each_build_records_where_its_appimage_came_from(tmp_path, monkeypatch, capsys):
    """#112: the report's Evidence names each AppImage's source: --source if given, else what `uitest fetch` wrote next to it, else
    the local file."""
    import json
    fake_cells(monkeypatch, (0, 0), (0, 0))
    d1 = tmp_path / "a"; d1.mkdir(); a1 = d1 / "Oolite.AppImage"; a1.write_text("x")
    (d1 / "Oolite.AppImage.source.json").write_text(json.dumps({"text": "release 1.93.1-264 of OoliteProject/oolite",
                                                                 "url": "https://github.com/OoliteProject/oolite/releases/tag/1.93.1-264"}))
    d2 = tmp_path / "b"; d2.mkdir(); a2 = d2 / "Oolite.AppImage"; a2.write_text("x")
    d3 = tmp_path / "c"; d3.mkdir(); a3 = d3 / "Oolite.AppImage"; a3.write_text("x")
    hostrun.main(["base:%s" % a1, "new:%s" % a2, "loc:%s" % a3, "--env", "marco", "--out", str(tmp_path / "res"), "--name", "s", "-q", "--desc", "d",
                  "--source", "new=https://github.com/stickleprojects/oolite/actions/runs/7"])
    res = tmp_path / "res"; md = (res / "s.md").read_text(); raw = (res / "s-base.raw").read_text()
    assert '"source": {"text": "release 1.93.1-264 of OoliteProject/oolite"' in raw
    ev = md.split("## Evidence")[1].split("\n## ")[0]
    assert "| [release 1.93.1-264 of OoliteProject/oolite](https://github.com/OoliteProject/oolite/releases/tag/1.93.1-264) |" in ev
    assert "| https://github.com/stickleprojects/oolite/actions/runs/7 |" in ev
    assert "| a local file; its source was not given (--source) |" in ev and str(tmp_path) not in ev   # no local path in the report
    assert hostrun.main(["base:%s" % a1, "--env", "marco", "--out", str(res), "-q", "--desc", "d", "--source", "nope=x"]) == 2
    assert "--source for unknown label 'nope'" in capsys.readouterr().err
