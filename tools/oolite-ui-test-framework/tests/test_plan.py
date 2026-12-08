"""session.plan pinned for every environment in environments.toml, in every combination of its inputs (#111).

tests/fixtures/plan_golden.json was recorded before the probes became one module per compositor. The restructure must not change
any answer: which probes are kept, which backend start() picks, what runs after the compositor starts, and which key injector is used.
If an environment is added or changed on purpose, record its new answers with:
    PYTHONPATH=src python3 tests/test_plan.py > tests/fixtures/plan_golden.json
"""
import itertools
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
from oolite_ui_test_framework import registry, session   # noqa: E402

GOLDEN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", "plan_golden.json")


def answers():
    """{environment: {"backend=B display=D render=R": plan}} for every environment and every combination of the three inputs."""
    out = {}
    for name, env in sorted(registry.load()[0].items()):
        out[name] = {"backend=%d display=%d render=%d" % c: session.plan(env, *map(bool, c))
                     for c in itertools.product((0, 1), repeat=3)}
    return out


def test_plan_matches_the_recorded_answers():
    with open(GOLDEN) as f: want = json.load(f)
    got = answers()
    assert sorted(got) == sorted(want), "environments differ from the recording: record them again (see this file's docstring)"
    diffs = ["%s %s: %s, recorded %s" % (n, c, got[n][c], want[n][c]) for n in want for c in want[n] if got[n][c] != want[n][c]]
    assert not diffs, "\n".join(diffs)


def test_render_device_is_asked_only_when_it_decides():
    envs = registry.load()[0]; asked = []
    session.plan(envs["sway-native"], False, False, lambda: asked.append(1) or True)
    assert asked == []
    session.plan(envs["kwin-native"], False, False, lambda: asked.append(1) or True)
    assert asked == [1]


if __name__ == "__main__":
    print(json.dumps(answers(), indent=1, sort_keys=True))
