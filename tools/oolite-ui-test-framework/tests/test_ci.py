"""`uitest ci-plan` (ci.py, #108): a selection of environments, checked against environments.toml, as one CI job per Docker image."""
import json

import pytest

from oolite_ui_test_framework import ci, hostrun, registry

ENVS, _ = registry.load()


def toml(tmp_path, sets):
    """environments.toml with its own [sets] (the last section) replaced by these lines."""
    p = tmp_path / "environments.toml"
    p.write_text(open(registry.DEFAULT_PATH).read().split("\n[sets]\n")[0] + "\n[sets]\n" + sets)
    return str(p)


def test_all_is_every_environment_a_runner_can_run_and_says_what_it_left_out():
    names, skipped = ci.select("all", ENVS, {})
    assert names == [n for n, e in ENVS.items() if not ci.not_in_ci(e)]
    assert set(skipped) == {n for n, e in ENVS.items() if ci.not_in_ci(e)}
    assert {e.kind for n, e in ENVS.items() if n in names} <= {"x11", "wayland"} and not any(ENVS[n].headed for n in names)
    assert "ui-tests-gnome.yaml" in skipped["gnome-wayland-native"] and "host" in skipped["host-x11"] and "headed" in skipped["kwin-xwayland-headed"]


def test_sessions_select_by_session_and_names_mix_with_them_in_registry_order():
    names, _ = ci.select("openbox, xwayland", ENVS, {})
    assert names == [n for n, e in ENVS.items() if n == "openbox" or (e.session == "XWayland" and not ci.not_in_ci(e))]
    assert all(ENVS[n].session == "Wayland native" for n in ci.select("wayland", ENVS, {})[0])


@pytest.mark.parametrize("text,msg", [
    ("nosuch", r"'nosuch' is not an environment, an OS or a set\. Selections: all, x11, xwayland, wayland; OSes: arch, debian, fedora, ubuntu; sets: none defined; environments: marco"),
    ("debian+wayland", "debian\\+wayland selects no environment: no environment is in all of debian, wayland"),
    ("ubuntu+", "\\+ joins two selections"),
    ("", "no selection"),
    (" , ", "no selection"),
    ("host-x11", "host-x11 cannot run in this pipeline: the live desktop"),
    ("gnome-wayland-native", "cannot run in this pipeline: a GNOME desktop: the UI tests \\(GNOME\\) pipeline"),
])
def test_a_bad_selection_fails_early_saying_why(text, msg):
    with pytest.raises(ci.SelectionError, match=msg): ci.select(text, ENVS, {})


def test_a_set_that_leaves_nothing_to_run_says_what_it_left_out():
    with pytest.raises(ci.SelectionError, match=r"nothing to run in this pipeline: gnome-wayland-native \(a GNOME desktop"):
        ci.select("g", ENVS, {"g": ["gnome-wayland-native"]})


def test_sets_come_from_environments_toml_and_are_checked(tmp_path):
    assert ci.load_sets(ENVS, toml(tmp_path, 'quick = ["openbox", "kwin-native"]\n')) == {"quick": ["openbox", "kwin-native"]}
    for line, msg in [('openbox = ["marco"]\n', "sets.openbox: openbox is already an environment"),
                      ('all = ["marco"]\n', "sets.all: all is already a built-in selection"),
                      ('ubuntu = ["marco"]\n', "sets.ubuntu: ubuntu is already a built-in selection"),
                      ('q = ["marco", "nosuch"]\n', "sets.q: no environment called nosuch"),
                      ('q = []\n', "sets.q: must be a list of environment names")]:
        with pytest.raises(registry.RegistryError, match=msg): ci.load_sets(ENVS, toml(tmp_path, line))


def test_standard_is_the_ci_default_and_leaves_out_only_what_a_runner_cannot_run():
    sets = ci.load_sets(ENVS)
    names, skipped = ci.select("standard", ENVS, sets)
    assert set(names) == {"openbox", "openbox-fedora", "openbox-ubuntu", "mutter-xwayland", "kwin-native", "weston-native", "sway-native"}
    assert list(skipped) == ["mutter-native"] and "ui-tests-gnome.yaml" in skipped["mutter-native"]
    assert {ENVS[n].session for n in names} == {"X11", "XWayland", "Wayland native"}


def test_the_plan_is_one_job_per_image_with_the_devices_its_environments_need():
    jobs = ci.plan(["openbox", "kwin-native", "marco", "sway-native"], ENVS)
    assert jobs == [{"image": "arch", "envs": "openbox,marco", "devices": []},
                    {"image": "wayland", "envs": "kwin-native,sway-native", "devices": ["/dev/udmabuf"]}]


def test_every_environment_toml_adds_is_in_a_job_with_no_workflow_change():
    names, _ = ci.select("all", ENVS, {})
    planned = [n for j in ci.plan(names, ENVS) for n in j["envs"].split(",")]
    assert sorted(planned) == sorted(names) and all(ENVS[n].image for n in planned)


def test_the_command_prints_the_matrix_json_and_exits_2_on_a_bad_selection(capsys):
    assert hostrun.main(["ci-plan", "openbox,kwin-native"]) == 0
    out = capsys.readouterr()
    assert json.loads(out.out)["include"][0] == {"image": "arch", "envs": "openbox", "devices": []}
    assert "job arch     openbox" in out.err
    assert hostrun.main(["ci-plan", "nosuch"]) == 2
    assert "uitest ci-plan: 'nosuch' is not an environment" in capsys.readouterr().err


def test_an_os_selects_its_environments_and_plus_means_in_both():
    assert ci.select("fedora", ENVS, {})[0] == ["openbox-fedora"]
    assert ci.select("arch+xwayland", ENVS, {})[0] == ["kwin-xwayland", "sway-xwayland", "mutter-xwayland", "weston-xwayland"]
    assert ci.select("q+x11", ENVS, {"q": ["openbox", "kwin-native"]})[0] == ["openbox"]


def test_ubuntu_wayland_is_the_gnome_desktops_which_the_gnome_pipeline_runs():
    with pytest.raises(ci.SelectionError, match=r"nothing to run in this pipeline: gnome-wayland-native \(a GNOME desktop"):
        ci.select("ubuntu+wayland", ENVS, {})
    names, skipped = ci.select("ubuntu", ENVS, {})
    assert names == ["openbox-ubuntu"] and "gnome-wayland-x11" in skipped
    assert ci.select("ubuntu+wayland", ENVS, {}, gnome=True)[0] == ["gnome-wayland-native", "gnome-wayland-native-noplugins"]   # wayland = native Wayland


def test_the_gnome_pipeline_runs_every_gnome_desktop_and_nothing_else_one_job_each():
    names, skipped = ci.select("all", ENVS, {}, gnome=True)
    assert names == [n for n, e in ENVS.items() if e.kind == "stages"] and len(names) == 4
    assert "ui-tests.yaml" in skipped["openbox"]
    with pytest.raises(ci.SelectionError, match="openbox cannot run in this pipeline: not a GNOME desktop"): ci.select("openbox", ENVS, {}, gnome=True)
    jobs = ci.plan(names, ENVS, gnome=True)
    assert [j["envs"] for j in jobs] == names and len({j["key"] for j in jobs}) == 4 and all("-" not in j["key"] for j in jobs)
    assert {j["image"] for j in jobs} == {"oolite-stages-arch", "oolite-stages-ubuntu-26.04", "oolite-stages-ubuntu-26.04-noplugins"}


def test_the_gnome_plan_names_only_the_gnome_desktops_it_left_out(capsys):
    assert ci.main(["--gnome", "standard"]) == 0
    err = capsys.readouterr().err
    assert "job mutternative mutter-native" in err and "left out" not in err   # the rest of standard is the other pipeline's


def test_the_printed_json_is_a_matrix_github_accepts(capsys):
    # GitHub reads every top-level key but include/exclude as a matrix variable, which must be a list: a mapping there failed
    # the first CI trial's desktops job before it started ("A mapping was not expected", run 48356663003).
    assert hostrun.main(["ci-plan", "all"]) == 0
    out = capsys.readouterr()
    matrix = json.loads(out.out)
    assert matrix["include"]
    for key, value in matrix.items():
        assert key in ("include", "exclude") or isinstance(value, list), "%s is not a list: %r" % (key, value)
    assert "left out gnome-wayland-native: " in out.err
