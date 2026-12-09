"""`uitest merge` (hostrun.merge_sets, #108): one build's result sets from separate CI jobs joined into one set, which reports the
same desktop matrix as one run over all the environments. The fixture is a real run: rel264 on openbox, kwin-xwayland and
mutter-xwayland, 1 run each with F12 (#80 step 2c smoke 2)."""
import json
import os
import re

import pytest

from oolite_ui_test_framework import hostrun, registry, report

WHOLE = os.path.join(os.path.dirname(__file__), "fixtures", "rel264-3-desktops.raw")
LINES = open(WHOLE).read().splitlines()


def split(tmp_path, name, envs, **head):
    """The fixture cut down to these environments, as its own set (a CI job's)."""
    out = []
    for ln in LINES:
        if ln.startswith("SET "):
            h = dict(json.loads(ln[4:]), envs=envs, **head); out.append("SET " + json.dumps(h))
        elif ln.startswith(("PURPOSE ", "BUILD ")) or re.search(r"\bwm=(%s)\b" % "|".join(envs), ln): out.append(ln)
    p = tmp_path / (name + ".raw"); p.write_text("\n".join(out) + "\n"); return str(p)


def matrix(raw, tmp_path):
    md = str(tmp_path / (os.path.basename(raw) + ".md"))
    report.main([raw, md, "--control", "rel264", "--candidates", "", "--registry", registry.DEFAULT_PATH])
    text = open(md).read(); start = text.index("## Desktop matrix")
    end = text.find("\n## ", start + 1)
    return text[start:end if end > 0 else None]


def test_merged_job_sets_report_the_same_matrix_as_the_whole_run(tmp_path):
    a = split(tmp_path, "job-arch", ["openbox"]); w = split(tmp_path, "job-wayland", ["kwin-xwayland", "mutter-xwayland"])
    raw = hostrun.merge_sets([a, w], str(tmp_path / "merged"))
    head = json.loads(open(raw).readline()[4:])
    assert head["envs"] == ["openbox", "kwin-xwayland", "mutter-xwayland"] and head["merged"] == [a, w] and head["name"] == "merged"
    assert sorted(open(raw).read().splitlines()[1:]) == sorted(ln for ln in LINES if not ln.startswith("SET "))
    m = matrix(raw, tmp_path)
    assert m.startswith("## Desktop matrix") and "| Arch | Openbox 3.6.1 | X11 | 1/1 ✅" in m and "| Arch | KWin 6.8.4 | XWayland | 1/1 ✅" in m
    assert m == matrix(WHOLE, tmp_path)


@pytest.mark.parametrize("head,msg", [
    ({"runs": 3}, r"the sets differ in runs \(1, 3\)"),
    ({"sha256": "other"}, "the sets differ in sha256"),
    ({"label": "up266"}, "the sets differ in label"),
])
def test_sets_that_do_not_belong_together_are_refused(tmp_path, capsys, head, msg):
    a = split(tmp_path, "a", ["openbox"]); b = split(tmp_path, "b", ["kwin-xwayland"], **head)
    with pytest.raises(SystemExit): hostrun.merge_sets([a, b], str(tmp_path / "m"))
    assert re.search(msg, capsys.readouterr().err)


def test_an_environment_in_two_sets_is_refused_and_the_command_says_why(tmp_path, capsys):
    a = split(tmp_path, "a", ["openbox"]); b = split(tmp_path, "b", ["openbox", "kwin-xwayland"])
    assert hostrun.main(["merge", str(tmp_path / "m"), a, b]) == 2
    assert "openbox is in more than one set: its runs would be counted twice" in capsys.readouterr().err
    assert hostrun.main(["merge", str(tmp_path / "m"), a, split(tmp_path, "c", ["kwin-xwayland"])]) == 0
    assert os.path.exists(tmp_path / "m.raw") and os.path.exists(tmp_path / "m-env.txt")
