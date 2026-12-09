"""Which environments a CI run tests, and the jobs that run them (#108): `uitest ci-plan SELECTION`.

SELECTION is a comma-separated list of any of:
  all                     every environment a GitHub runner can run
  x11, xwayland, wayland  every such environment of that session (wayland = native Wayland)
  arch, debian, ubuntu..  every environment on that OS (the first word of its OS in the report, lower case)
  a set                   a [sets] entry in environments.toml, e.g. standard = ["openbox", "kwin-native"]
  an environment          its name in environments.toml
joined with + for the environments in all of them: ubuntu+wayland, arch+xwayland, standard+x11.
Every name is checked against environments.toml before anything runs; an unknown one fails with the valid ones.

Some environments cannot run on a GitHub runner: the live desktop (kind host), a headed compositor (it needs the host's display
and GPU), and, until #108 phase 2, the GNOME stages. `all`, a session and a set leave them out and say so; naming one fails.

The plan is one job per Docker image, so each job builds (or restores from cache) only its own image. Printed as one JSON line,
{"include": [{"image", "envs", "devices"}]}, for a workflow's matrix (`strategy.matrix: fromJSON(...)`); the jobs and the
environments left out, with the reason, go to stderr. Nothing else may go in that JSON: GitHub reads every other top-level key
as a matrix variable, which must be a list, and fails the job before it starts ("A mapping was not expected").
Adding an environment to environments.toml adds it to the plan: no workflow change."""
import argparse
import json
import sys
import tomllib

from . import registry

SESSION_SETS = {"x11": "X11", "xwayland": "XWayland", "wayland": "Wayland native"}
BUILTIN_SETS = ("all",) + tuple(SESSION_SETS)


class SelectionError(ValueError):
    """A selection names something environments.toml does not have, or leaves nothing to run."""


def os_key(env):
    """The OS selection an environment belongs to: the first word of its OS, lower case ("Ubuntu 26.04" -> ubuntu)."""
    return (env.os_name.split() or [""])[0].lower()


def load_sets(envs, path=None):
    """[sets] of environments.toml -> {name: [environment names]}. A set's name may not be an environment's or a built-in one."""
    with open(path or registry.DEFAULT_PATH, "rb") as f:
        sets = tomllib.load(f).get("sets", {})
    builtin = BUILTIN_SETS + tuple(sorted({os_key(e) for e in envs.values()}))
    for name, members in sets.items():
        if name in envs or name in builtin:
            raise registry.RegistryError("sets.%s: %s is already %s: give the set another name" % (
                name, name, "an environment" if name in envs else "a built-in selection (%s)" % ", ".join(builtin)))
        if not (isinstance(members, list) and members and all(isinstance(m, str) for m in members)):
            raise registry.RegistryError("sets.%s: must be a list of environment names, e.g. %s = [\"openbox\", \"kwin-native\"]" % (name, name))
        unknown = [m for m in members if m not in envs]
        if unknown: raise registry.RegistryError("sets.%s: no environment called %s" % (name, ", ".join(unknown)))
    return sets


def not_in_ci(env):
    """Why a GitHub runner cannot run this environment, or "" if it can."""
    if env.kind == "host": return "the live desktop: run it on your own machine (uitest --host)"
    if env.headed: return "headed: the compositor needs the host's display and GPU"
    if env.kind == "stages": return "a GNOME stages environment: runs locally until #108 phase 2 (its image is about 5 GB)"
    return ""


def _term(t, envs, sets):
    """One selection term -> the environment names it means, in environments.toml order."""
    oses = sorted({os_key(e) for e in envs.values()})
    if t == "all": return list(envs)
    if t in SESSION_SETS: return [n for n, e in envs.items() if e.session == SESSION_SETS[t]]
    if t in oses: return [n for n, e in envs.items() if os_key(e) == t]
    if t in sets: return list(sets[t])
    if t in envs: return [t]
    raise SelectionError("%r is not an environment, an OS or a set. Selections: %s; OSes: %s; sets: %s; environments: %s" % (
        t, ", ".join(BUILTIN_SETS), ", ".join(oses), ", ".join(sets) or "none defined", ", ".join(envs)))


def select(text, envs, sets):
    """SELECTION -> ([environment names to run, in environments.toml order], {name: why it was left out})."""
    tokens = [t.strip() for t in (text or "").split(",")]
    if not any(tokens): raise SelectionError("no selection: give all, %s, an OS, a set (%s) or environment names" % (
        ", ".join(SESSION_SETS), ", ".join(sets) or "none defined"))
    chosen, skipped = set(), {}
    for t in filter(None, tokens):
        terms = [x.strip() for x in t.split("+")]
        if not all(terms): raise SelectionError("%r: + joins two selections, e.g. ubuntu+wayland" % t)
        group = set(_term(terms[0], envs, sets))
        for x in terms[1:]: group &= set(_term(x, envs, sets))
        if len(terms) == 1 and t in envs and not_in_ci(envs[t]):
            raise SelectionError("%s cannot run in CI: %s" % (t, not_in_ci(envs[t])))
        if not group: raise SelectionError("%s selects no environment: no environment is in all of %s" % (t, ", ".join(terms)))
        for n in group:
            why = not_in_ci(envs[n])
            if why: skipped[n] = why
            else: chosen.add(n)
    for n in chosen: skipped.pop(n, None)
    if not chosen: raise SelectionError("nothing to run in CI: %s" % "; ".join("%s (%s)" % kv for kv in sorted(skipped.items())))
    return [n for n in envs if n in chosen], {n: skipped[n] for n in envs if n in skipped}


def plan(names, envs):
    """Environment names -> one job per Docker image, in the order the images first appear: [{image, envs, devices}]."""
    jobs = {}
    for n in names:
        e = envs[n]; j = jobs.setdefault(e.image, {"image": e.image, "envs": [], "devices": []})
        j["envs"].append(n); j["devices"] += [d for d in e.devices if d not in j["devices"]]
    return [dict(j, envs=",".join(j["envs"])) for j in jobs.values()]


def main(argv):
    p = argparse.ArgumentParser(prog="uitest ci-plan", description="The CI jobs for a selection of environments (#108).")
    p.add_argument("selection", help="all, x11, xwayland, wayland, a [sets] name or environment names, comma separated")
    p.add_argument("--registry", default=None, help="environments.toml to read (default: the framework's)")
    a = p.parse_args(argv)
    envs, _ = registry.load(a.registry)
    try:
        names, skipped = select(a.selection, envs, load_sets(envs, a.registry))
    except (SelectionError, registry.RegistryError) as e:
        print("uitest ci-plan: %s" % e, file=sys.stderr); return 2
    jobs = plan(names, envs)
    for j in jobs: print("job %-8s %s%s" % (j["image"], j["envs"], " (devices: %s)" % ", ".join(j["devices"]) if j["devices"] else ""), file=sys.stderr)
    for n, why in skipped.items(): print("left out %s: %s" % (n, why), file=sys.stderr)
    print(json.dumps({"include": jobs}))
    return 0
