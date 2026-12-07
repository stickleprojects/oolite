"""registry: reading environments.toml, its validation errors, and a check that the shipped file is consistent with the Dockerfiles."""
import os
import tomllib

import pytest

from oolite_ui_test_framework import registry

TOML = registry.DEFAULT_PATH


def test_shipped_registry_parses_and_is_consistent():
    envs, images = registry.load(TOML)
    assert {"marco", "xfwm4", "openbox", "muffin", "kwin", "mutter", "kwin-xwayland", "sway-native", "host-native"} <= set(envs)
    for e in envs.values():
        if e.kind == "stages":   # its image is stages/distros/<distro>/Dockerfile
            assert os.path.exists(os.path.join(os.path.dirname(TOML), "stages", "distros", e.cell[0], "Dockerfile")) and e.image == ""
        else:
            assert e.image in images and os.path.exists(os.path.join(os.path.dirname(TOML), images[e.image]["dockerfile"]))
        assert e.session in registry.SESSIONS


def test_old_raw_names_are_preserved():
    envs, _ = registry.load(TOML)
    assert envs["kwin"].session == "X11" and envs["kwin-xwayland"].session == "XWayland" and envs["mutter-native"].session == "Wayland native"


def test_probe_specs_with_field_restriction():
    envs, _ = registry.load(TOML)
    assert envs["kwin-xwayland"].probe_specs == [("kwin", ("framed", "focused")), ("x11", None)]
    assert envs["marco"].probe_specs == [("x11", None)]


def test_adding_a_wm_is_one_entry():
    data = tomllib.load(open(TOML, "rb"))
    before = len(registry.parse(data)[0])
    data["env"]["fvwm"] = {"family": "fvwm", "session": "X11", "image": "arch", "kind": "x11", "start": ["fvwm"]}
    envs, _ = registry.parse(data)
    assert len(envs) == before + 1 and envs["fvwm"].settle == 4.0 and envs["fvwm"].probes == ["x11"]


@pytest.mark.parametrize("patch,msg", [({"session": "Mir"}, "session"), ({"kind": "vm"}, "kind"), ({"image": "nope"}, "unknown image"),
                                        ({"probes": ["telepathy"]}, "unknown probe"), ({"bogus": 1}, "unknown key"), ({"start": []}, "start command")])
def test_validation_errors(patch, msg):
    data = tomllib.load(open(TOML, "rb"))
    e = {"family": "f", "session": "X11", "image": "arch", "kind": "x11", "start": ["f"]}; e.update(patch)
    data["env"]["bad"] = e
    with pytest.raises(registry.RegistryError, match=msg):
        registry.parse(data)


def test_missing_required_key():
    with pytest.raises(registry.RegistryError, match="missing 'family'"):
        registry.parse({"images": {"arch": {"os": "Arch"}}, "env": {"x": {"session": "X11", "image": "arch", "kind": "x11"}}})


def test_every_environment_has_an_os_from_its_distro_or_its_image():
    """The desktop matrix's OS column (#102): the stages environments name their distro, the rest take the image's os."""
    envs, _ = registry.load(TOML)
    assert all(e.os_name for e in envs.values())
    assert (envs["kwin"].os_name, envs["openbox-fedora"].os_name, envs["sway-native"].os_name, envs["gnome-wayland-native"].os_name) == (
        "Debian 12", "Fedora 44", "Arch", "Ubuntu 26.04")
    with pytest.raises(registry.RegistryError, match="images.arch: missing 'os'"):
        registry.parse({"images": {"arch": {"dockerfile": "d"}}, "env": {}})
    with pytest.raises(registry.RegistryError, match="unknown key"):   # set by parse, never by an [env] table
        registry.parse({"images": {"arch": {"os": "Arch"}}, "env": {"x": {"family": "f", "session": "X11", "image": "arch", "kind": "x11",
                                                                          "start": ["f"], "os_name": "Mars"}}})


def test_mouse_is_not_available_where_keys_need_fake_input():
    envs, _ = registry.load(TOML)
    assert not envs["marco"].mouse_na and not envs["kwin-xwayland"].mouse_na   # kwin-xwayland clicks through fake-input


def test_f12_runs_where_a_probe_sees_the_full_screen_state_and_keys_reach_the_game():
    """F12 is judged by full-screen state, which the X11, KWin, sway, GNOME and weston probes all report, so it is no longer X11-only (#43). Native
    sessions with no way to inject keys say so (keys_na), rather than failing F12."""
    envs = registry.load()[0]
    runs_f12 = {n for n, e in envs.items() if e.sees_window_state and not e.keys_na and e.kind != "host"}
    assert {"kwin-native", "kwin-xwayland", "sway-xwayland", "sway-native", "marco"} <= runs_f12   # sway-native: virtual keys (#44)
    assert {"gnome-wayland-native", "gnome-wayland-x11", "mutter-native"} <= runs_f12   # GNOME Shell: keys through uitest-shellinput (#45)
    assert {"weston-native", "weston-xwayland"} <= runs_f12   # weston: the VNC seat's keys, full screen from the scene graph's layer (#53)
    assert {n for n, e in envs.items() if e.family == "weston"} == {n for n, e in envs.items() if e.keys == "vnc"}
