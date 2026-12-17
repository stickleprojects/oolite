"""Statistical verdicts for uitest. Pure python3 stdlib, no AI. Usage: report.py RAW OUT.md [options]; report.py --selftest
Values that are NA / not tested (anything other than 0 or 1) are NOT MEASURED: they are left out of every count and statistic and
shown as NA in the tables. They are never failures. SKIP lines in the raw file ("not available: ...") are listed in their own table."""
import sys, argparse, json, os, re

from . import geometry, matrix, registry
from .markers import Column
from math import comb

ALPHA = 0.05
CRIT = ("frame", "focus", "splash_centred", "splash_bare", "centred", "renders")

def fisher(fa, na, fb, nb):
    """One-sided exact Fisher p. Returns (p_more, p_fewer): P(build has >= fb failures | totals), P(<= fb)."""
    tot = fa + fb; N = na + nb
    den = comb(N, tot) if tot else 1
    pm = sum(comb(nb, k) * comb(na, tot - k) for k in range(fb, min(nb, tot) + 1)) / den
    pf = sum(comb(nb, k) * comb(na, tot - k) for k in range(max(0, tot - na), fb + 1)) / den
    return pm, pf

def can_reach(na, nb):
    """Smallest possible one-sided p for these sample sizes (all control runs fail, no build run fails)."""
    return 1 / comb(na + nb, nb)

def status(r, c):
    """1 pass, 0 fail, None not measured (NA / not tested). An exited run fails every criterion."""
    if r.get("exited") == "1": return 0
    v = r.get(c, "NA")
    if c == "centred" and r.get("dx", "NA") == "NA" and "source" not in r: return None
    if c == "t_centred" and r.get("t_dx", "NA") == "NA" and r.get("t_ok") != "0": return None
    return int(v) if v in ("0", "1") else None

def fails(rs):
    """{criterion: (failures, measured runs)}"""
    out = {}
    for c in CRIT:
        st = [status(r, c) for r in rs]
        out[c] = (sum(1 for x in st if x == 0), sum(1 for x in st if x is not None))
    return out

def run_passes(r):
    """True if every measured criterion and every test that ran passed in this run, False if any failed, None if nothing was measured.
    The run's TEST lines count as well as its RESULT criteria, so a run of TEST-only checks (e.g. --tests click) is measured (#124)."""
    st = [status(r, c) for c in CRIT] + [1 if o == "passed" else 0 for _, o, _ in r.get("_tests", ()) if o in ("passed", "failed")]
    if 0 in st: return False
    return True if 1 in st else None


def clean_runs(rs):
    """(runs where every test passed, measured runs): the '9/10' score"""
    v = [run_passes(r) for r in rs]
    return sum(1 for x in v if x), sum(1 for x in v if x is not None)


def compare(ctl, bld, minruns):
    """ctl, bld: lists of result dicts. Returns (verdict, detail, pvals)."""
    if not ctl or not bld: return "NO DATA", "", {}
    fa, fb = fails(ctl), fails(bld)
    use = [c for c in CRIT if fa[c][1] and fb[c][1]]          # measured on both sides
    if not use: return "NOT MEASURED", "no criterion measured on both sides", {}
    pv = {c: fisher(fa[c][0], fa[c][1], fb[c][0], fb[c][1]) for c in use}
    shown = [c for c in use if fa[c][0] or fb[c][0]]
    det = "; ".join("%s failed in %d of %d runs, control in %d of %d, p=%.3g" % (c, fb[c][0], fb[c][1], fa[c][0], fa[c][1], min(pv[c])) for c in shown) or "no failures on either side (%d v %d runs)" % (len(bld), len(ctl))
    ok = [c for c in use if min(fa[c][1], fb[c][1]) >= minruns and can_reach(fa[c][1], fb[c][1]) < ALPHA]
    if not ok: return "INCONCLUSIVE", det, pv
    if any(pv[c][0] < ALPHA for c in ok): return "REGRESSED", det, pv
    if any(pv[c][1] < ALPHA for c in ok): return "FIXED", det, pv
    return "UNCHANGED", det, pv

def equiv(ctl, bld, minruns):
    v, det, pv = compare(ctl, bld, minruns)
    if v in ("NO DATA", "INCONCLUSIVE", "NOT MEASURED"): return v, det
    if v == "UNCHANGED": return "SAME", det
    return "DIFFERS(p=%.3g)" % min(min(pv[c]) for c in pv), det

def flaky(rs):
    f = fails(rs)
    return any(0 < f[c][0] < f[c][1] for c in CRIT)

REG = {}   # raw wm id -> {family, session, where} from environments.toml (set by set_registry); else ids are parsed by name
FAMILY_NAMES = {}   # family -> its name in the report, from environments.toml's [families.*] tables (#121)

def set_registry(envs):
    REG.clear(); FAMILY_NAMES.clear()
    FAMILY_NAMES.update({k: f.name for k, f in registry.families(envs).items()})
    for n, e in envs.items(): REG[n] = {"family": e.family, "session": e.session, "where": e.where, "probes": list(e.probes), "image": e.image, "distro": e.distro,
                                        "random_placement": e.random_placement, "os": e.os_name}

POSITION_CRITS = ("centred", "splash_centred", "t_centred")   # window position: not a feature where the compositor places windows at random

def load(raw, tol=geometry.DEFAULT_TOL):
    cells, order = {}, []
    global SKIPS
    SKIPS = []; VERS.clear(); HOSTENV.clear(); TESTS.clear(); TAGS.clear()
    META["purpose"] = None; META["builds"] = []; META["sets"] = []; WARNINGS.clear()
    runs_t = {}   # (wm, screen, build, run) -> [(test, outcome, reason)] from the TEST lines
    for line in open(raw):
        if line.startswith("WARN "):
            d = dict(kv.split("=", 1) for kv in line.split(" text=")[0].split()[1:] if "=" in kv)
            WARNINGS.append((d.get("wm", "-"), d.get("build", "-"), d.get("run", "?"), line.split(" text=", 1)[-1].strip())); continue
        if line.startswith("HARD "):
            d = dict(kv.split("=", 1) for kv in line.split(" reason=")[0].split()[1:] if "=" in kv)
            SKIPS.append((d.get("wm", "-"), d.get("screen", "-"), d.get("build", "-"), "hard failure: " + line.split(" reason=", 1)[-1].strip()))
            continue
        if line.startswith("SET "):   # one per build's result set: when, how many runs, where, with which framework (#112 evidence)
            try: v = json.loads(line[4:])
            except ValueError: continue
            if v.get("label") not in {x.get("label") for x in META["sets"]}: META["sets"].append(v)
            continue
        if line.startswith("PURPOSE ") or line.startswith("BUILD "):
            try:
                v = json.loads(line.split(" ", 1)[1])
                if line.startswith("PURPOSE"): META["purpose"] = v
                elif (v.get("label"), v.get("sha256")) not in {(b.get("label"), b.get("sha256")) for b in META["builds"]}:
                    META["builds"].append(v)   # sets joined by cell (run_unattended.sh) repeat it: one row per build (#66)
            except ValueError: pass
            continue
        if line.startswith("WMVER") or line.startswith("HOSTENV"):
            d = dict(kv.split("=", 1) for kv in line.split()[1:] if "=" in kv)
            d = {k: v.replace("_", " ") for k, v in d.items()}
            if line.startswith("WMVER"): VERS[d.get("wm", "")] = d.get("version", "")
            else: HOSTENV.update(d)
            continue
        if line.startswith("TEST "):
            head, _, why = line.partition(" reason=")
            d = dict(kv.split("=", 1) for kv in head.split()[1:] if "=" in kv)
            TESTS.append((d.get("wm", "-"), d.get("build", "-"), d.get("test", "-"), d.get("outcome", "-"), why.strip()))
            runs_t.setdefault((d.get("wm", "-"), d.get("screen", "-"), d.get("build", "-"), d.get("run", "?")), []).append(
                (d.get("test", "-"), d.get("outcome", "-"), why.strip()))
            if "column" in d: TAGS[d.get("test", "-")] = (d["column"], d.get("window", ""))
            continue
        if line.startswith("SKIP"):
            head, _, why = line.partition("reason=")
            d = dict(kv.split("=", 1) for kv in head.split()[1:] if "=" in kv)
            SKIPS.append((d.get("wm", "-"), d.get("screen", "-"), d.get("build", "-"), why.strip()))
        if line.startswith("RESULT"):
            d = geometry.apply(dict(kv.split("=", 1) for kv in line.split()[1:]), tol)   # re-judge centring from recorded geometry
            if REG.get(d.get("wm"), {}).get("random_placement"):   # as the tests: centring is NOT APPLICABLE there, so it counts nowhere (#53)
                d.update({c: "NA" for c in POSITION_CRITS})
            if "t_frame" in d:
                global CRIT
                CRIT = ("frame", "focus", "splash_centred", "splash_bare", "centred", "renders", "t_frame", "t_focus", "t_centred")
            k = (d["wm"], d["screen"], d["build"])
            if k not in cells: order.append(k)
            cells.setdefault(k, []).append(d)
    attach_tests(cells, order, runs_t)
    return cells, order


def attach_tests(cells, order, runs_t):
    """Give each RESULT run its TEST lines (r["_tests"]), and make a run for TEST lines that have no RESULT line, so the checks that
    exist only as TEST lines (keys, click, saved size, ...) are judged too (#124). A TEST line with no screen= (an old raw file)
    goes with the run of the same environment, build and run number."""
    left = dict(runs_t)
    for (wm, sc, b), rs in cells.items():
        for r in rs:
            r["_tests"] = left.pop((wm, sc, b, r.get("run", "?")), None) or left.pop((wm, "-", b, r.get("run", "?")), None) or []
    for (wm, sc, b, run), ts in left.items():
        if all(o == "skipped" for _, o, _ in ts): continue
        k = (wm, sc, b)
        if k not in cells: order.append(k)
        cells.setdefault(k, []).append({"wm": wm, "screen": sc, "build": b, "run": run, "_tests": ts})
    for rs in cells.values():
        rs.sort(key=lambda r: int(r["run"]) if str(r.get("run", "")).isdigit() else 0)

def uniq(seq):
    return list(dict.fromkeys(seq))

VERS = {}; HOSTENV = {}; TESTS = []   # TESTS: (wm, build, test, outcome, reason) per TEST line
TAGS = {}   # test -> (column, window) from its TEST lines (#109); an old raw file has none, and the matrix reads it with matrix.LEGACY
OPTIONS = {"all_columns": False}   # --all-columns: every matrix column, "not run" where nothing ran (to see the gaps)
SESS_ORDER = {"X11": 0, "XWayland": 1, "Wayland native": 2}

def parse_wm(wm):
    """raw wm id -> (family, session, is_host). Registry first; else by name. Ids: marco | kwin-xwayland | sway-native | host-x11-marco | host-kde-xwayland | host-kde-native."""
    if wm in REG: return REG[wm]["family"], REG[wm]["session"], REG[wm]["where"] == "host"
    host = wm.startswith("host-")
    if host: wm = wm[5:]
    if wm.endswith("-xwayland"): fam, ses = wm[:-9], "XWayland"
    elif wm.endswith("-native"): fam, ses = wm[:-7], "Wayland native"
    elif host and wm.startswith("x11-"): fam, ses = wm[4:], "X11"
    else: fam, ses = wm, "X11"
    return fam, ses, host

FALLBACK = {}   # id -> version, from --versions FILE (lines "id=version") for raw data that has no WMVER lines

def vkey(v):
    if not v: return (1,)           # unknown versions sort last within a family
    return (0,) + tuple(int(x) if x.isdigit() else 0 for x in re.findall(r"\d+", v or "")) or (0,)

def wm_info(wm):
    """(sort key, display name 'family version (session)', 'WM / compositor' family+version, session label)"""
    fam, ses, host = parse_wm(wm)
    ver = VERS.get(wm) or FALLBACK.get(wm, "")
    if host and HOSTENV:
        fam = HOSTENV.get("wm", fam) if ses != "X11" or fam in ("", "x11", "host") else fam
        ver = HOSTENV.get("version", "") if fam == HOSTENV.get("wm", fam) else ver
    ver = "" if ver == "unknown" else ver
    base = ("%s %s" % (fam, ver or "?")).strip()
    ses_l = ses + (", " + REG[wm]["distro"] if REG.get(wm, {}).get("distro") else "")   # openbox on Fedora is not the Arch openbox row
    return (host, fam.lower(), vkey(ver), SESS_ORDER[ses], wm), "%s (%s)" % (base, ses_l), base, ses_l

def where(wm):
    return "host" if (REG[wm]["where"] == "host" if wm in REG else wm.startswith("host-")) else "docker"

def desk_key(w):
    """The desktop matrix's row order everywhere (#112): OS, then window manager and version, then session; the live desktop last."""
    k = wm_info(w)[0]
    return (k[0], describe(w)[0].lower()) + k[1:]


def sort_wms(wms):
    return sorted(wms, key=desk_key)

def host_section(cells, minruns_h):
    """One row per live-desktop session x SDL driver x check, even when nothing was run."""
    he = HOSTENV
    if not he: return []
    st = he.get("session", "unknown"); desk = he.get("desktop", "unknown"); wmn = he.get("wm", "unknown"); ver = he.get("version", "")
    det = "%s / %s %s / %s session" % (desk, wmn, "" if ver == "unknown" else ver, st)
    plan = [("X11", "x11")] if st == "x11" else [("XWayland", "x11"), ("Wayland native", "wayland")]
    hskips = [s for s in SKIPS if s[0].startswith("host")]
    L = ["", "## Live desktop (--host): everything it would test", "",
         "Detected: **%s**. SDL driver is forced per row. Counts are runs passed / runs measured, per build." % det.strip(), "",
         "| where | session | SDL driver | check | status | detail |", "|---|---|---|---|---|---|"]
    for ses, sdl in plan:
        byb = {}
        for (wm, sc, b), rs in cells.items():
            fam, s_, host = parse_wm(wm)
            if host and s_ == ses: byb.setdefault(b, []).extend(rs)
        rs = [r for v in byb.values() for r in v]
        for chk in ("frame", "focus", "centred", "toggle"):
            if not rs:
                status, why = "not tested", (hskips[0][3] if hskips else "host run not completed")
            elif chk == "toggle":
                tr = {b: [r for r in v if "t_ok" in r] for b, v in byb.items()}
                if not any(tr.values()): status, why = "not tested", "toggle (F12) not requested: add --toggle"
                else: status, why = "measured", ", ".join("%s %s" % (b, count(sum(1 for r in v if r["t_ok"] != "0"), len(v))) for b, v in tr.items() if v)
            else:
                meas = {b: [x for x in (status_of(r, chk) for r in v) if x is not None] for b, v in byb.items()}
                if not any(meas.values()):
                    status, why = "NA", "cannot be measured from outside" + ("; question skipped / --no-prompt" if ses == "Wayland native" else "")
                else:
                    ans = [a.split(":")[1] for r in rs for a in r.get("asked", "").split(",") if a.startswith(chk + ":") and ":" in a]
                    why = ", ".join("%s %s" % (b, count(sum(1 for x in m if x == 1), len(m))) for b, m in meas.items() if m)
                    if ans:
                        status = "asked: " + ("yes" if all(x == "y" for x in ans) else "no" if all(x == "n" for x in ans) else "mixed")
                        why = "user answered y in %d of %d runs, n in %d (%s)" % (ans.count("y"), len(ans), ans.count("n"), why)
                    else:
                        status = "measured"
                        if any(r.get("source") == "compositor" for r in rs): why += "; compositor probe"
            L.append("| host | %s | %s | %s | %s | %s |" % (ses, sdl, chk, status, why))
    return L

def count(passed, runs):
    """Every pass count in the report: runs passed / runs, then the verdict (#102): '3/3 (PASS)', '0/3 (FAIL)'."""
    if not runs: return "0/0 (not measured)"
    return "%d/%d (%s)" % (passed, runs, "PASS" if passed == runs else "FAIL")


def status_of(r, c):
    return status(r, c)

def cells_by_host(cells, ses):
    out = []
    for (wm, sc, b), rs in cells.items():
        fam, s, host = parse_wm(wm)
        if host and s == ses: out.append(rs)
    return out

META = {"purpose": None, "builds": [], "sets": []}
WARNINGS = []
LAST = {}   # counts from the last report() call, for exit codes
OUT_ORDER = ["REGRESSED", "SUSPECT", "STILL BROKEN", "FIXED", "NEEDS MORE RUNS", "WORKS", "NOT MEASURABLE"]
MAIN_CRITS = ("frame", "focus", "splash_centred", "splash_bare", "centred", "renders")   # splash_bare: 1 = no title bar on the splash (#94)
TEST_NAMES = {"frame": "has_frame", "focus": "gets_focus", "splash_centred": "splash_centred", "splash_bare": "splash_has_no_title_bar", "centred": "game_window_centred", "renders": "title_menu_is_displayed", "toggle": "f12_toggle"}
TOGGLE_CRITS = ("t_frame", "t_focus", "t_centred")


def crit_outcome(fa, na, fb, nb, minruns):
    """One criterion, control (fa failures of na measured runs) v candidate (fb of nb). Returns (outcome, detail).
    WORKS / FIXED / STILL BROKEN / REGRESSED / SUSPECT / NEEDS MORE RUNS / NOT MEASURABLE."""
    if na == 0 or nb == 0: return "NOT MEASURABLE", "cannot be observed here"
    pm, pf = fisher(fa, na, fb, nb)
    powered = min(na, nb) >= minruns and can_reach(na, nb) < ALPHA
    if fa == 0 and fb == 0:
        if min(na, nb) >= minruns: return "WORKS", "passed in all %d and %d runs" % (na, nb)
        return "NEEDS MORE RUNS", "tested %d runs, all passed, below %d needed" % (min(na, nb), minruns)
    if fa > 0 and fb > 0:
        if powered and pm < ALPHA: return "REGRESSED", "fails more often (failed in %d of %d runs, control in %d of %d, p=%.3g)" % (fb, nb, fa, na, pm)
        if powered and pf < ALPHA: return "FIXED", "fails less often (failed in %d of %d runs, control in %d of %d, p=%.3g), still not perfect" % (fb, nb, fa, na, pf)
        return "STILL BROKEN", "fails in both (failed in %d of %d runs, control in %d of %d)" % (fb, nb, fa, na)
    if fa == 0:
        if powered and pm < ALPHA: return "REGRESSED", "failed in %d of %d runs, control in none of %d (p=%.3g)" % (fb, nb, na, pm)
        return "SUSPECT", "failed in %d of %d runs, control in none of %d: rerun with more runs" % (fb, nb, na)
    if powered and pf < ALPHA: return "FIXED", "control failed in %d of %d runs, candidate in none of %d (p=%.3g)" % (fa, na, nb, pf)
    return "NEEDS MORE RUNS", "control failed in %d of %d runs, candidate in none of %d, but too few runs for significance" % (fa, na, nb)


TOGGLE_NAMES = {"t_frame": "title bar after F12", "t_focus": "focus after F12", "t_centred": "centred after F12"}


def crit_name(c):
    """A RESULT criterion by the name of its matrix column, as the reader sees it ('splash no title bar', not 'splash_bare', #112);
    anything else (a column's own name) as it is."""
    if c in TOGGLE_NAMES: return TOGGLE_NAMES[c]
    col = next((col for col, cs in RESULT_COLUMNS.items() if cs == (c,)), None)
    return col.full_name if col else c


def combine(items):
    """[(criterion, outcome, detail)] -> (cell outcome, detail naming the criteria). Worst outcome wins; NOT MEASURABLE only if all are."""
    real = [i for i in items if i[1] != "NOT MEASURABLE"]
    if not real: return "NOT MEASURABLE", "; ".join("%s: %s" % (crit_name(c), d) for c, o, d in items) if items else ""
    top = min((i[1] for i in real), key=OUT_ORDER.index)
    det = "; ".join("%s %s" % (crit_name(c), d) for c, o, d in real if o == top)
    return top, det


# the matrix columns the RESULT criteria judge; every other column is judged from its TEST lines (#124)
RESULT_COLUMNS = {Column.TITLE_BAR: ("frame",), Column.FOCUS: ("focus",), Column.SPLASH_CENTRED: ("splash_centred",),
                  Column.SPLASH_NO_TITLE_BAR: ("splash_bare",), Column.GAME_CENTRED: ("centred",), Column.RENDERS: ("renders",),
                  Column.F12: TOGGLE_CRITS}


def column_items(ctl, bld, minruns):
    """[(Column, outcome, detail)] for each matrix column with TEST lines on both sides, judged from those TEST lines: keys, click,
    saved size, F12 big, launch, preconditions, ... and the columns RESULT criteria judge too (title bar, F12, ...), whose TEST lines
    can fail where the criteria pass: the F12 test fails when the window stays full screen, which t_frame / t_focus / t_centred do
    not see (#151). A run passes a column only if every test of it that ran passed."""
    side = lambda rs: [t for r in rs for t in r.get("_tests", ())]
    tc, tb = side(ctl), side(bld)
    out = []
    for col, names in matrix.column_tests([t for t, _, _ in tc + tb], TAGS).items():
        a, b = matrix.cell_for(tc, names), matrix.cell_for(tb, names)
        if not (a.runs and b.runs): continue
        out.append((col,) + crit_outcome(a.runs - a.passed, a.runs, b.runs - b.passed, b.runs, minruns))
    return out


def cell_outcomes(ctl, bld, minruns, has_probe=True):
    """-> {'frame':(outcome, detail), 'focus':.., 'centred':.., 'toggle':.., '<column>': .. for the TEST-only columns, 'cell': (outcome, detail)}
    A criterion's entry takes its column's TEST-line outcome when that is worse or a change (FIXED over WORKS), so a check the
    criteria cannot see is still judged (#151)."""
    fa, fb = fails(ctl), fails(bld); res = {}; allitems = []
    def go(crits):
        out = []
        for c in crits:
            if c not in fa: out.append((c, "NOT MEASURABLE", "cannot be observed here")); continue
            o, d = crit_outcome(fa[c][0], fa[c][1], fb[c][0], fb[c][1], minruns); out.append((c, o, d))
        return out
    for c in MAIN_CRITS:
        res[c] = combine(go([c])); allitems += go([c])
    tog = [c for c in TOGGLE_CRITS if c in fa and fa[c][1] and fb.get(c, (0, 0))[1]]
    if tog:
        t = go(tog); res["toggle"] = combine(t); allitems += t
    else:
        res["toggle"] = ("NOT TESTED", "toggle not run in this data (no --toggle)" if has_probe else "no probe sees the window's full-screen state in this environment")
    for col, o, d in column_items(ctl, bld, minruns):
        if col in (Column.GAME_CENTRED, Column.SPLASH_CENTRED): continue   # the criteria re-judge centring with --tol; the TEST line used the run's
        key = "toggle" if col == Column.F12 else RESULT_COLUMNS[col][0] if col in RESULT_COLUMNS else col.full_name
        if key in res and res[key][0] in OUT_ORDER and OUT_ORDER.index(res[key][0]) <= OUT_ORDER.index(o): continue   # the criteria say as much or worse
        res[key] = (o, "%s %s" % (col.full_name, d) if key != col.full_name else d); allitems.append((col.full_name, o, d))
    res["cell"] = combine(allitems)
    return res


def test_grid(tests, builds):
    """'What ran where': per build, environment x test with runs passed / measured ('3/3 (PASS)', '1/3 (FAIL)'), '–' where every run skipped, then the
    skip reasons and where each applied, so a whole run can be read off one table."""
    if not tests: return []
    names = sorted({t for _, _, t, _, _ in tests}); short = [n[5:] if n.startswith("test_") else n for n in names]
    L = ["## What ran where", "", "Each cell is runs passed / runs measured, then PASS or FAIL; – = not run, see the reasons below.", ""]
    for b in builds:
        rows = [t for t in tests if t[1] == b]
        if not rows: continue
        if len(builds) > 1: L += ["**%s**" % b, ""]
        L += ["| environment | " + " | ".join(short) + " |", "|---|" + "---|" * len(names)]
        for wm in sort_wms(uniq([t[0] for t in rows])):
            cells = []
            for n in names:
                o = [t[3] for t in rows if t[0] == wm and t[2] == n]
                m = [x for x in o if x != "skipped"]; p = sum(x == "passed" for x in m)
                cells.append("" if not o else "–" if not m else count(p, len(m)))
            L.append("| %s | %s |" % (desk(wm), " | ".join(cells)))
        for wm in sort_wms(uniq([w for w, _, sb, _ in SKIPS if sb == b and w not in {t[0] for t in rows}])):   # environments that never ran
            L.append("| %s | %s |" % (desk(wm), " | ".join("–" for _ in names)))
        L.append("")
    why = {}
    for wm, b, n, o, r in tests:
        if o == "skipped": why.setdefault(r or "no reason given", {}).setdefault(n[5:] if n.startswith("test_") else n, set()).add(wm)
    for wm, _, b, r in SKIPS:
        if b in builds and not any(t[0] == wm and t[1] == b for t in tests): why.setdefault(r[:160], {}).setdefault("every test", set()).add(wm)
    if why:
        L += ["**Not run, and why:**", ""] + ["- %s: %s" % (r, "; ".join("%s (%s)" % (n, ", ".join(sorted(w))) for n, w in sorted(d.items())))
                                               for r, d in sorted(why.items())] + [""]
    return L


LIMITS = ("NOT MEASURABLE", "NOT APPLICABLE")   # skips that are a limit of the environment, not a choice of the run (NOT TESTED)


def limits_table(tests):
    """'What cannot be tested where': each test some environment cannot measure, the environments that cannot (with a numbered reason)
    and how many environments did measure it. Built from the run's own skip reasons, so a limit that is fixed drops off by itself."""
    lim = {}   # (test, wm) -> reason
    for wm, b, n, o, r in tests:
        if o == "skipped" and (r or "").startswith(LIMITS): lim.setdefault((n, wm), r.replace(wm, "this environment"))   # one reason, not one per environment
    if not lim: return []
    measured = {}
    for wm, b, n, o, r in tests:
        if o != "skipped": measured.setdefault(n, set()).add(wm)
    lim = {k: r for k, r in lim.items() if k[1] not in measured.get(k[0], set())}   # measured in another run here: not a limit
    if not lim: return []
    names = sorted({n for n, _ in lim}); wms = sort_wms(uniq([w for _, w in lim]))
    reasons = sorted(set(lim.values())); ref = {r: "L%d" % (i + 1) for i, r in enumerate(reasons)}
    every = uniq([t[0] for t in tests])
    L = ["## What cannot be tested where", "",
         "Tests an environment cannot measure, from this run's skip reasons (NOT TESTED, a choice of the run, is not listed). A limit that is "
         "fixed drops off this table by itself. See LESSONS.md and the issues for each.", "",
         "| test | " + " | ".join(desk(w) for w in wms) + " | measured in |", "|---|" + "---|" * (len(wms) + 1)]
    for n in names:
        cells = [ref[lim[(n, w)]] if (n, w) in lim else "" for w in wms]
        L.append("| %s | %s | %d of %d environments |" % (n[5:] if n.startswith("test_") else n, " | ".join(cells), len(measured.get(n, ())), len(every)))
    L += [""] + ["- **%s** %s" % (ref[r], r) for r in reasons] + [""]
    return L


# what no test here checks, whatever the run: a pass never says anything about these (#68)
NEVER_COVERED = [
    "gameplay beyond the title menu: flying, docking, trading, saving and loading (#49)",
    "networking and HTTPS, e.g. the Expansions Manager's downloads",
    "sound (the containers have no sound device)",
    "GPU rendering: containers render in software, llvmpipe (#48)",
    "real desktops and hardware, unless a host-* environment is listed above (#13)",
    "host distributions other than the test images the environments run in",
]


def scope_section(tests, builds):
    """'What a pass covers': the tests that were measured (passed or failed, not skipped) and where, from the run's own TEST lines,
    then what no test covers. Returns (markdown lines, one console line). A pass is only ever a statement about this list."""
    meas = [t for t in tests if t[1] in builds and t[3] in ("passed", "failed")]
    names = uniq(n[5:] if n.startswith("test_") else n for _, _, n, _, _ in meas)
    envs = sort_wms(uniq(t[0] for t in meas))
    hosts = [w for w in envs if where(w) == "host"]
    imgs = uniq(REG[w].get("image") or "stages" for w in envs if w in REG and where(w) == "docker")   # a stages environment has no image key
    where_ = "%d environment(s): %s" % (len(envs), "; ".join(desk(w) for w in envs)) if envs else "no environment (nothing was measured)"
    L = ["## What a pass covers", "",
         "PASS (or a passing count) means only that these tests passed, in these environments, for the builds named above. "
         "It is not a statement that the build works.", "",
         "- **Tests measured:** " + (", ".join(names) or "none"),
         "- **Windows measured:** " + (matrix.windows_measured(names, TAGS) or "none"),
         "- **Where:** " + where_,
         "- **Hosts:** " + "; ".join(x for x in ("Docker images %s, software rendering" % "/".join(imgs) if imgs else "",
                                                 "live desktop" if hosts else "") if x) if envs else "- **Hosts:** none",
         "", "**Never covered by these tests, whatever the result:**", ""] + ["- " + x for x in NEVER_COVERED] + [""]
    wins = [w.label for w in matrix.windows_of(names, TAGS)]
    on = "the " + " and the ".join(wins) if wins else "no window"
    line = "Scope: %d test(s) on %s in %d environment(s)%s; not covered: gameplay, HTTPS, sound, GPU%s (see 'What a pass covers' in the report)" % (
        len(names), on, len(envs),
        " (containers, software rendering)" if imgs and not hosts else "", "" if hosts else ", real desktops")
    return L, line


def describe(wm):
    """(OS, window manager, session) of an environment, for the desktop matrix (#102)."""
    fam, ses, host = parse_wm(wm)
    ver = VERS.get(wm) or FALLBACK.get(wm, "")
    if host:
        return (HOSTENV.get("os", "this computer"), matrix.wm_name(HOSTENV.get("wm", fam), HOSTENV.get("version", ""), FAMILY_NAMES), matrix.session_name(ses))
    return REG.get(wm, {}).get("os") or "?", matrix.wm_name(fam, ver, FAMILY_NAMES), matrix.session_name(ses)


def build_title(b, control, builds):
    """The heading over one build's matrix when a report has several: 'Build `x` (control)', 'Build `y` (candidate 2 of 2)'."""
    if len(builds) < 2: return ""
    cands = [x for x in builds if x != control]
    role = "control" if b == control else "candidate %d of %d" % (cands.index(b) + 1, len(cands)) if len(cands) > 1 else "candidate"
    return "Build `%s` (%s)" % (b, role)


def desktop_matrix(tests, builds, envs, never_ran, known=None, all_columns=None, control=None, ran_by=None):
    """'Desktop matrix': per build, one row per desktop and one column per matrix column with results (every column with --all-columns),
    with the known issues as notes. ran_by: build -> the environments it ran or tried (with several builds, each matrix shows only
    those, so a candidate that ran one desktop is not a table of 'not run', #124). Returns (markdown lines, plain-text grid for the terminal,
    {build: rows}, which the Summary reads)."""
    known = matrix.load_known() if known is None else known
    all_columns = OPTIONS["all_columns"] if all_columns is None else all_columns
    L = ["## Desktop matrix", ""]; T = []; by_build = {}
    for b in builds:
        mine = [e for e in envs if e in ran_by[b]] if ran_by and len(builds) > 1 else envs
        rows = matrix.build_rows(tests, b, mine, describe, never_ran, TAGS, all_columns)
        if not rows: continue
        by_build[b] = rows
        notes = matrix.number_notes(rows, known)
        title = build_title(b, control, builds)
        if title: L += ["**%s**" % title, ""]
        L += matrix.markdown(rows, notes)
        T.append(("%s\n" % title if title else "") + matrix.text(rows, notes))
    return L, "\n\n".join(T), by_build


def decoration_table(cells, builds):
    """'Window decorations loaded' (#98): per environment and build, the libdecor plugin the game mapped and in how many runs host GTK
    was mapped into it (RESULT decor_plugin= host_gtk=). Only runs that recorded them; empty if none did."""
    rows = []
    for (wm, sc, b), rs in cells.items():
        rec = [r for r in rs if r.get("decor_plugin", "NA") != "NA"]
        if not rec or b not in builds: continue
        plug = ", ".join("%s (%d)" % (p, n) for p, n in sorted({r["decor_plugin"]: sum(1 for x in rec if x["decor_plugin"] == r["decor_plugin"]) for r in rec}.items()))
        gtk = sum(1 for r in rec if r.get("host_gtk") == "1")
        rows.append((desk_key(wm), "| %s | %s | %s | %s | %s |" % (desk(wm), b, plug, "yes, in %d of %d runs" % (gtk, len(rec)) if gtk else "no", len(rec))))
    if not rows: return []
    same = {re.sub(r" \(\d+\)", "", r.split(" | ")[2]) + "|" + r.split(" | ")[3] for _, r in rows}   # plugin names and host GTK, run counts aside
    if len(same) == 1 and next(iter(same)).endswith("|no"):   # a table whose rows all say the same is one sentence (#112)
        plug = next(iter(same)).split("|")[0]
        return ["## Window decorations loaded", "",
                "In all %d environment/build pairs, in every run, the game had loaded libdecor plugin `%s` once its window was up, and no GTK library "
                "from the host (#98). `none`: no plugin (libdecor-rs has none)." % (len(rows), plug), ""]
    return ["## Window decorations loaded", "",
            "Which libdecor plugin the game had loaded once its window was up, with the number of runs, and whether a GTK library from the "
            "host was loaded into the game (#98). `none`: no plugin (libdecor-rs has none). `:bundled` = from the AppImage, `:host` = from the system.", "",
            "| desktop | build | libdecor plugin (runs) | host GTK loaded | runs |", "|---|---|---|---|---|"] + [r for _, r in sorted(rows)] + [""]


def desk(wm):
    """The one name of a desktop everywhere in the report: 'Ubuntu 26.04 · GNOME 50.1 · Wayland' (#112)."""
    return desktop_name(*describe(wm))


def cell_name(wm, sc, multi):
    return desk(wm) + (" at " + sc if multi and sc not in ("-", "host") and not wm.startswith("host") else "")


def regressions_line(n, what):
    """The regressions count in words a reader cannot misread: plain "no regressions"
    when there are none, the capitalised verdict only when something did regress."""
    return "%d %s REGRESSED" % (n, what) if n else "no regressions"


FORK = "stickleprojects/oolite"
_BARE_REF = re.compile(r"(?<![\w/#\[`])#(\d{1,5})\b")


def full_refs(lines):
    """Bare fork issue numbers ("#98") as links naming the repo, because the report is read in upstream threads, where "#98" means
    OoliteProject's own #98 (#112). The Purpose (the runner's own words) and code blocks are left as written."""
    out, code, purpose = [], False, False
    for ln in lines:
        if ln.startswith("```"): code = not code
        elif ln.startswith("## "): purpose = ln == "## Purpose"
        if not code and not purpose and "#" in ln:
            ln = _BARE_REF.sub(lambda m: "[%s#%s](https://github.com/%s/issues/%s)" % (FORK, m.group(1), FORK, m.group(1)), ln)
        out.append(ln)
    return out


def role_note(label, role, comparison, control):
    """The line under a single-build report's title when the build is one side of a comparison (#112), or [] when it is not.
    A reader who opens the control's own report sees its failures; this says they are the starting point, and where the comparison is."""
    if role not in ("control", "candidate"): return []
    link = "[`%s.md`](%s.md)" % (comparison, comparison) if comparison else "the comparison report"
    if role == "control":
        return ["> **One build of a comparison.** `%s` is the **control**, the build the others are measured against: its failures are"
                " the starting point, not new problems. What changed between the builds is in %s." % (label, link), ""]
    return ["> **One build of a comparison.** `%s` is a **candidate**, measured against the control `%s`. What changed between the builds"
            " is in %s." % (label, control or "?", link), ""]


def desktop_name(os_, wm, session):
    """One name for a desktop in the Summary: 'Ubuntu 26.04 · GNOME 50.1 · Wayland' (#112)."""
    return " · ".join(x for x in (os_, wm, session) if x and x != "?")


def issue_ref(link):
    """An issue link as a markdown link that names its repository, 'stickleprojects/oolite#106': the report is read upstream (#112)."""
    parts = link.rstrip("/").split("/")
    if len(parts) >= 7 and parts[2] == "github.com" and parts[5] in ("issues", "pull"):
        return "[%s/%s#%s](%s)" % (parts[3], parts[4], parts[6], link)
    return link


def runs_text(counts):
    """[(passed, runs)] -> '0/3' for one desktop, '0/3 each' when all have the same count, else '0/3, 1/3' in desktop order."""
    got = uniq("%d/%d" % pr for pr in counts)
    if len(got) == 1: return got[0] + (" each" if len(counts) > 1 else "")
    return ", ".join("%d/%d" % pr for pr in counts)


FAILURE_KINDS = {"failed": "❌ failed", "known bug": "❌ known bug", "flaky": "⚠️ flaky"}   # in this order in the table


def failure_rows(rows, known):
    """The failed checks in one build's desktop-matrix rows, one entry per (kind, column, issue), in kind then column order:
    [(kind, column, [desktop names], [(passed, runs)], link)]. kind: 'flaky' if some runs passed; else 'known bug' if known_issues.toml
    has the cell, else 'failed'. Built from the matrix, so every failed check is in it, TEST-only ones included (#112)."""
    groups = {}
    for row in rows:
        for col, c in row.cells.items():
            if c.state != matrix.FAIL: continue
            k = next((k for k in known if col in k["columns"] and row.env in k["envs"]), None)
            kind = "flaky" if c.passed else "known bug" if k else "failed"
            g = groups.setdefault((kind, col, (k or {}).get("link", "")), ([], []))
            g[0].append(desktop_name(row.os, row.wm, row.session)); g[1].append((c.passed, c.runs))
    kinds, cols = list(FAILURE_KINDS), list(matrix.COLUMNS)
    return [(kind, col, d, r, link) for (kind, col, link), (d, r) in sorted(groups.items(), key=lambda x: (kinds.index(x[0][0]), cols.index(x[0][1])))]


def pass_line(title, rows):
    """'**`rel264`:** 1 of 3 desktops pass every check.' A desktop that measured nothing is counted apart, never as a pass."""
    meas = [r for r in rows if any(c.state in (matrix.PASS, matrix.FAIL) for c in r.cells.values())]
    ok = [r for r in meas if all(c.state != matrix.FAIL for c in r.cells.values())]
    off = len(rows) - len(meas)
    return "**%s:** %d of %d desktop%s pass%s every check%s." % (title, len(ok), len(meas), "" if len(meas) == 1 else "s", "es" if len(meas) == 1 else "",
                                                                  "; %d more measured nothing" % off if off else "")


VERDICT_MARK = {"REGRESSED": "🔴", "FIXED": "🟢", "STILL BROKEN": "⚪", "SUSPECT": "🟡", "NEEDS MORE RUNS": "🟡", "WORKS": "✅",
                "NOT MEASURABLE": "➖", "NOT TESTED": "➖"}
CRIT_COLUMN = {c: col for col, cs in RESULT_COLUMNS.items() for c in cs}
CRIT_COLUMN["toggle"] = Column.F12


def verdict_table(b, control, outs, multi):
    """Mock-up C of #112: one candidate's cells counted by verdict, REGRESSED always shown (0 is the answer a reader looks for), with
    where, and for a change which checks changed."""
    by = {}
    for k in sorted((k for k in outs if k[2] == b), key=lambda k: (desk_key(k[0]), k[1])):
        by.setdefault(outs[k]["cell"][0], []).append(k)
    checks = lambda k, o: uniq((CRIT_COLUMN[c].full_name if c in CRIT_COLUMN else c) for c, v in outs[k].items() if c != "cell" and v[0] == o)
    def where_(o, k):
        name = cell_name(k[0], k[1], multi)
        if o in ("WORKS", "NOT TESTED", "NOT MEASURABLE"): return name
        if o == "NEEDS MORE RUNS":   # name only the checks that may have changed (the control failed), not those that passed too few times
            what = ", ".join(uniq((CRIT_COLUMN[c].full_name if c in CRIT_COLUMN else c) for c, v in outs[k].items()
                                  if c != "cell" and v[0] == o and "control failed" in v[1]))
            return "%s (may be fixed: %s)" % (name, what) if what else name
        what = ", ".join(checks(k, o))
        fixed = checks(k, "FIXED") if o != "FIXED" else []   # the worst verdict names the desktop; a fix there is still said (#112)
        return "%s (%s%s)" % (name, what, "; fixed: " + ", ".join(fixed) if fixed else "") if what else name
    L = ["| `%s` against `%s` | Desktops | Where |" % (b, control), "|---|---|---|"]
    for o in ["REGRESSED"] + [o for o in OUT_ORDER + ["NOT TESTED"] if o != "REGRESSED" and o in by]:
        ks = by.get(o, [])
        L.append("| %s %s | %d | %s |" % (VERDICT_MARK[o], o, len(ks), "; ".join(where_(o, k) for k in ks)))
    return L + [""]


def failures_grid(mx_rows, builds, control):
    """'What failed' (#112, mock-up B): per build, the desktop matrix cut down to the desktops and the checks with a failure, then one
    line naming every desktop that passed every check. For a reader who wants only the problems; the full matrix follows."""
    single = len(builds) == 1
    L = ["## What failed", ""]
    for b in builds:
        rows = mx_rows.get(b)
        if rows is None: continue
        title = "`%s`" % b + ("" if single else " (control)" if b == control else "")
        bad = [r for r in rows if any(c.state == matrix.FAIL for c in r.cells.values())]
        cols = [c for c in matrix.columns_of(rows) if any(r.cells[c].state == matrix.FAIL for r in bad)]
        clean = [desktop_name(r.os, r.wm, r.session) for r in rows if r not in bad and any(c.state == matrix.PASS for c in r.cells.values())]
        if not single: L += ["**%s**" % title, ""]
        if bad:
            cell = lambda c: "%d/%d %s" % (c.passed, c.runs, matrix.SYMBOL[c.state]) if c.state in (matrix.PASS, matrix.FAIL) else matrix.SYMBOL.get(c.state, "not run")
            L += ["| Desktop | " + " | ".join(c.full_name for c in cols) + " |", "|---|" + ":-:|" * len(cols)]
            L += ["| %s | %s |" % (desktop_name(r.os, r.wm, r.session), " | ".join(cell(r.cells[c]) for c in cols)) for r in bad] + [""]
        else:
            L += ["No check failed.", ""]
        if clean:
            L += ["**Passed every check (%d):** %s." % (len(clean), "; ".join(clean)), ""]
    return L if len(L) > 2 else []


def summary_section(mx_rows, builds, control, cand, outs, multi, scope_line, not_tested, has_control=True, known=None):
    """'Summary' (#112, mock-ups A and C): what is broken, whether anything regressed, and what was tested, on the first screen.
    has_control: the control label has runs in the file (an old raw file has RESULT lines but no matrix, so mx_rows cannot tell)."""
    known = matrix.load_known() if known is None else known
    single = len(builds) == 1
    L = ["## Summary", ""]
    for b in builds:
        rows = mx_rows.get(b)
        if rows is None: continue
        title = "`%s`" % b + ("" if single else " (control)" if b == control else "")
        L += [pass_line(title, rows), ""]
        fr = failure_rows(rows, known)
        if fr:
            L += ["| | Check that failed | Where | Runs passed | Issue |", "|---|---|---|---|---|"]
            L += ["| %s | %s (%s) | %s | %s | %s |" % (FAILURE_KINDS[kind], col.full_name, col.description, "; ".join(d), runs_text(r), issue_ref(link) if link else "")
                  for kind, col, d, r, link in fr] + [""]
    if single:
        L += ["**Regressions:** none can be stated. This run tested one build, so there is no baseline to compare with. To compare, run "
              "again with two `label:AppImage` arguments: the first is the control, the build the others are measured against.", ""]
    elif not has_control:
        L += ["**Regressions:** none can be stated. The control `%s` has no runs in this file, so nothing was compared. Render again with "
              "`--control LABEL`, one of: %s." % (control, ", ".join(builds)), ""]
    else:
        L += ["**Regressions and fixes**, each candidate against the control (verdicts per desktop; how they are decided is under "
              "*Outcomes* below):", ""]
        for b in builds:
            if b != control and b in cand: L += verdict_table(b, control, outs, multi)
    if not_tested: L += ["**Not tested** (never ran, so neither passed nor failed): " + "; ".join(not_tested), ""]
    return L + ["**Scope:** " + scope_line[len("Scope: "):].replace("(see 'What a pass covers' in the report)", "(see *What a pass covers* below)"), ""]


def run_line(sets):
    """The line under the title: when, how many runs, at which screen size, with which framework, from the result sets' SET lines.
    An old raw file has none: no line."""
    if not sets: return []
    made = sorted(uniq(x["made"][:16].replace("T", " ") for x in sets if x.get("made")))
    runs = uniq(str(x["runs"]) for x in sets if x.get("runs") is not None)
    screens = uniq(sc for x in sets for sc in x.get("screens") or [])
    ver = uniq(x["uitest_version"] for x in sets if x.get("uitest_version"))
    parts = (["Run started " + " and ".join(made)] if made else []) + (["%s runs per desktop" % " or ".join(runs)] if runs else []) + \
            (["at " + ", ".join(screens)] if screens else []) + (["framework uitest " + ", ".join(ver)] if ver else [])
    return [", ".join(parts) + ".", ""] if parts else []


def reproduce(sets, control):
    """The command line(s) that make the same run again, from the SET lines: one command for builds run with the same options."""
    sets = sorted(sets, key=lambda x: x.get("label") != control)   # the first label is the control
    key = lambda x: (tuple(x.get("envs") or ()), tuple(x.get("screens") or ()), x.get("runs"), bool(x.get("toggle")), x.get("tests") or "")
    out = []
    for g in uniq(key(x) for x in sets):
        envs, screens, runs, toggle, tests = g
        out.append("./uitest.py " + " ".join("%s:%s" % (x["label"], x.get("file") or "APPIMAGE") for x in sets if key(x) == g)
                   + (" --env " + ",".join(envs) if envs else "") + (" --screens " + ",".join(screens) if screens else "")
                   + (" --runs %s" % runs if runs is not None else "") + (" --toggle" if toggle else "") + (" --tests " + tests if tests else "")
                   + ' --desc "what the run is for"')
    return out


def source_text(build):
    """Where a build's AppImage came from (#112): what the run recorded (`uitest fetch`'s release or CI run, or --source), as a link
    when it has a web page; a raw file from before that says it was not recorded."""
    src = build.get("source") or next((x.get("source") for x in META["sets"] if x.get("label") == build.get("label") and x.get("source")), None)
    if isinstance(src, dict) and src.get("text"):
        return "[%s](%s)" % (src["text"], src["url"]) if src.get("url") and src["url"] != src["text"] else src["text"]
    return "not recorded"   # an older raw file; its SET line's local path is not shown, as it means nothing to a reader elsewhere


def evidence_section(raw, outp, name, single, control, role):
    """'Evidence' (#112): the builds, when they ran, the command that repeats the run, and the files next to the report."""
    L = ["## Evidence", ""]
    if META["builds"]:
        L += ["**Builds:**", "", "| label | AppImage | sha256 (short) | source | note |", "|---|---|---|---|---|"]
        # a single-build report names the build's role only when it is one side of a comparison: alone, it is no one's control (#112)
        tag = lambda lb: (" (%s)" % role if role in ("control", "candidate") else "") if single else " (control)" if lb == control else ""
        L += ["| %s%s | %s | %s | %s | %s |" % (b["label"], tag(b["label"]), b["file"], b["sha256"], source_text(b), b.get("note") or "") for b in META["builds"]] + [""]
    for x in META["sets"]:
        bits = (["started %s" % x["made"][:16].replace("T", " ")] if x.get("made") else []) + (["AppImage built %s" % x["built"][:16].replace("T", " ")] if x.get("built") else []) \
               + (["framework uitest %s" % x["uitest_version"]] if x.get("uitest_version") else [])
        if bits: L.append("- `%s`: %s" % (x.get("label", "?"), ", ".join(bits)))
    cmds = reproduce(META["sets"], control)
    if cmds: L += ["", "To run it again, in tools/oolite-ui-test-framework with the AppImage(s) at hand:", "", "```"] + cmds + ["```"]
    d = os.path.dirname(os.path.abspath(outp))
    rel = os.path.relpath(os.path.abspath(raw), d)
    L += ["", "To render this report again from its raw file, with no reruns: `./uitest.py --report-only %s%s`" % (rel, "" if single else " --control " + control), ""]
    files = []
    for stem in uniq([name] + [x["name"] for x in META["sets"] if x.get("name")]):
        for suf, what in ((".raw", "raw results"), ("-env.txt", "host and tool versions"), (".logs", "logs"), (".shots", "screenshots")):
            if os.path.exists(os.path.join(d, stem + suf)): files.append("[`%s%s`](%s%s) %s" % (stem, suf, stem, suf, what))
    if files: L += ["**Files next to this report:**", ""] + ["- " + f for f in files] + [""]
    return L


def details(summary, lines):
    """A section folded away under a one-line summary; its ## heading stays inside, so it can still be found by name."""
    return ["<details><summary>%s</summary>" % summary, ""] + lines + ["</details>", ""] if lines else []


def report(raw, outp, control, cand, minruns, tol, equiv_label, name, header="", host_minruns=None, brief=False, role=None, comparison="", against=""):
    cells, order = load(raw, int(float(tol)) if str(tol).replace(".", "").isdigit() else geometry.DEFAULT_TOL)
    ran = uniq(k[0] for k in order); scs = uniq(k[1] for k in order); builds = uniq(k[2] for k in order)
    builds = uniq(builds + [s_[2] for s_ in SKIPS if s_[2] not in builds] + [t[1] for t in TESTS])
    extra = [s_[0] for s_ in SKIPS if s_[0] not in ran]   # asked for but never ran: NOT TESTED rows, and the run fails (#105)
    # not asked for: one line names them, never NOT TESTED rows or counts, which read as gaps (#138)
    not_requested = [n for n, v in REG.items() if v["where"] != "host" and n not in ran and n not in extra]
    wms = sort_wms(uniq(ran + extra))
    cand = [c for c in cand.split(",") if c] or [b for b in builds if b not in (control, equiv_label)]
    mr = lambda wm: (host_minruns or minruns) if wm.startswith("host-") or REG.get(wm, {}).get("where") == "host" else minruns
    multi = len({k[1] for k in order if not k[0].startswith("host-")}) > 1
    def has_probe(wm):
        e = REG.get(wm)
        if e is not None and "probes" in e: return any(p.split(":")[0] in registry.WINDOW_PROBES for p in e["probes"])
        return not wm.endswith("-native")
    reason = {}
    for w_, sc_, b_, why in SKIPS: reason.setdefault(w_, why)
    # outcomes[(wm, screen, build)] = cell_outcomes or ("NOT TESTED", reason)
    outs = {}; tested = []
    for wm in wms:
        wsc = [sc for sc in scs if (wm, sc, control) in cells] or ["-"]
        for sc in wsc:
            ctl = cells.get((wm, sc, control), [])
            for b in builds:
                if b == control: continue
                bld = cells.get((wm, sc, b), [])
                if ctl and bld: outs[(wm, sc, b)] = cell_outcomes(ctl, bld, mr(wm), has_probe(wm)); tested.append((wm, sc, b))
                else:
                    why = reason.get(wm) or ("control `%s` has no runs here" % control if bld else "not requested")
                    nt = ("NOT TESTED", why); outs[(wm, sc, b)] = {k: nt for k in MAIN_CRITS + ("toggle", "cell")}
    bad = [k for k in tested if k[2] in cand and outs[k]["cell"][0] == "REGRESSED"]
    tc = [k for k in tested if k[2] in cand]
    anyc = lambda word: sum(1 for k in tc if any(o[0] == word for c, o in outs[k].items() if c != "cell"))
    LAST.clear(); LAST.update(tested=len(tc), regressed=len(bad), suspect=anyc("SUSPECT"), still_broken=anyc("STILL BROKEN"), more_runs=anyc("NEEDS MORE RUNS"),
                              measured=sum(1 for k in tc if outs[k]["cell"][0] not in ("NOT MEASURABLE", "NOT TESTED")))
    # environments that never ran (a HARD line: setup error, timeout, unusable pytest run). They count as neither a pass nor a fail in the
    # numbers above, so they are named in the summary and fail the run (#105): an environment that was not tested must never read as PASS.
    LAST["not_tested"] = uniq("%s (%s)" % (cell_name(w_, sc_, multi), why[len("hard failure: "):][:80]) for w_, sc_, b_, why in SKIPS
                              if why.startswith("hard failure: ") and b_ in builds)
    single = len(builds) == 1
    if single:
        rs_all = [r for k, v in cells.items() if k[2] == control for r in v]
        LAST.update(measured=sum(1 for r in rs_all if run_passes(r) is not None), regressed=sum(1 for r in rs_all if run_passes(r) is False))
    L = []   # the title and run line go on top once the desktop count is known
    if META["purpose"] is not None or META["builds"]:
        L += ["## Purpose", "", META["purpose"] or "Purpose: not given", ""]
    # ---- headline
    HL = []
    for b in builds:
        if b == control or b not in cand: continue
        mine = [(k, v["cell"]) for k, v in outs.items() if k[2] == b]
        by = {}
        for k, (o, d) in mine: by.setdefault(o, []).append((k, d))
        verdict_ = "NOT TESTED" if set(by) <= {"NOT TESTED"} else "FAIL" if "REGRESSED" in by else "NEEDS MORE RUNS" if ("SUSPECT" in by or "NEEDS MORE RUNS" in by) else "PASS"
        counts = ", ".join("%d %s" % (len(by[o]), o) for o in OUT_ORDER + ["NOT TESTED"] if o in by)
        HL.append("- **%s**: **%s** (%s)" % (b, verdict_, counts))
        for o in ("FIXED", "REGRESSED", "SUSPECT", "STILL BROKEN", "NOT TESTED"):
            if o in by:
                HL.append("  - %s: %s" % (o, "; ".join(cell_name(k[0], k[1], multi) + (" (%s)" % d if d and o != "NOT TESTED" else "") for k, d in by[o]) if o != "NOT TESTED"
                         else "%d environments (%s)" % (len(by[o]), "; ".join(sorted({d.split(":")[0][:60] for k, d in by[o]})))))
    bro = []
    for wm in wms:
        for sc in scs:
            ctl = cells.get((wm, sc, control))
            if not ctl: continue
            f = fails(ctl); bad_c = [c for c in MAIN_CRITS if f[c][0]]
            if bad_c: bro.append("%s (%s)" % (cell_name(wm, sc, multi), ", ".join(crit_name(c) for c in bad_c)))
    ctl_measured = sum(clean_runs(v)[1] for kk, v in cells.items() if kk[2] == control)
    HL.append("- %s%s fails on: %s" % (control, "" if single else " (control)", "; ".join(bro) or ("nothing" if ctl_measured else "nothing measured")))
    if LAST["not_tested"]: HL.append("- NOT TESTED (never ran, so neither passed nor failed): " + "; ".join(LAST["not_tested"]))
    if not_requested: HL.append("- Not in this run (not asked for): " + "; ".join(uniq(desk(w) for w in not_requested)))   # a headed twin has the same name
    test_failures = {}
    for b in builds:
        test_failures[b] = sum(fails(rs)[c][0] for (wm, sc, build), rs in cells.items() if build == b for c in CRIT)
    HL.append("- Failed measured criteria: " + ", ".join("%s %d" % (b, test_failures[b]) for b in builds))
    if not single: HL.append("- Control failures are baseline results, not candidate failures; pytest's failed count includes tests from both builds.")
    tot = {b: [sum(clean_runs(v)[i] for kk, v in cells.items() if kk[2] == b) for i in (0, 1)] for b in builds}
    HL.append("- Runs with every measured criterion passing: " + ", ".join("%s %s" % (b, count(*tot[b])) for b in builds))
    SL, scope_line = scope_section(TESTS, builds)
    never = {w_: why[len("hard failure: "):] for w_, sc_, b_, why in SKIPS if why.startswith("hard failure: ")}
    mx_envs = [w for w in uniq([t[0] for t in TESTS] + list(never)) if where(w) == "docker" or any(t[0] == w for t in TESTS)]
    ran_by = {b: {t[0] for t in TESTS if t[1] == b} | {w_ for w_, sc_, b_, why in SKIPS if b_ == b and why.startswith("hard failure: ")} for b in builds}
    ML, grid, mx_rows = desktop_matrix(TESTS, builds, mx_envs, never, control=control, ran_by=ran_by)
    n_desk = len(uniq(r.env for rows in mx_rows.values() for r in rows)) or len(ran)   # an old raw file (RESULT lines only) has no matrix
    has_control = any(k[2] == control for k in cells) or any(t[1] == control for t in TESTS)
    cands = [b for b in builds if b != control and b in cand]
    what = "`%s` against `%s`" % ("`, `".join(cands), control) if not single and cands and has_control else "`%s`" % "`, `".join(builds)
    head = ["# UI test report: %s on %d desktop%s" % (what, n_desk, "" if n_desk == 1 else "s"), ""] + (role_note(control, role, comparison, against) if single else []) + run_line(META["sets"])
    L = head + L + summary_section(mx_rows, builds, control, cand, outs, multi, scope_line, LAST["not_tested"], has_control)
    if grid: L += failures_grid(mx_rows, builds, control) + ML
    # ---- coverage table(s)
    for b in builds:
        if b == control or b not in cand: continue
        L += ["## Coverage: `%s` v control `%s`" % (b, control), "",
              "| desktop | where | screen | runs per build | %s | note |" % (" | ".join(TEST_NAMES[c] for c in MAIN_CRITS + ("toggle",))), "|---|---|---|---|" + "---|" * (len(MAIN_CRITS) + 2)]
        for wm in wms:
            for k in [k for k in outs if k[0] == wm and k[2] == b] or []:
                o = outs[k]; runs = ", ".join("%s %d" % (x, len(cells.get((wm, k[1], x), []))) for x in builds)
                note = o["cell"][1] if o["cell"][0] in ("NOT TESTED", "SUSPECT", "STILL BROKEN") else ""
                if o["cell"][0] != "NOT TESTED":
                    nt = "; ".join("%s: %s" % (crit_name(c), o[c][1]) for c in MAIN_CRITS + ("toggle",) if o[c][0] == "NOT TESTED")
                    note = "; ".join(x for x in (note, nt) if x)
                L.append("| %s | %s | %s | %s | %s | %s |" % (desk(wm), where(wm), k[1], runs, " | ".join(o[c][0] for c in MAIN_CRITS + ("toggle",)), note[:140]))
        L.append("")
    L += evidence_section(raw, outp, name, single, control, role)
    L += details("What a pass covers, and what these tests never cover", SL)
    L += ["## Verdict detail", ""] + HL + [""]
    L += decoration_table(cells, builds)
    if WARNINGS:
        L += ["## Warnings", ""] + ["- %s %s run %s: %s (the game was relaunched before the next test)" % (w[0], w[1], w[2], w[3]) for w in WARNINGS] + [""]
    if header: L += ["## Environment", "", "```", header.rstrip(), "```", ""]
    L += ["## Runs with every measured criterion passing", "", "A run counts only if all its measured criteria passed; unmeasured or skipped tests do not count as failures. Each cell is runs passed / runs measured, then PASS or FAIL.", "",
          "| desktop | screen | " + " | ".join(builds) + " |", "|---|---|" + "---|" * len(builds)]
    for k in sorted({(k[0], k[1]) for k in cells}, key=lambda k: (desk_key(k[0]), k[1])):
        L.append("| %s | %s | %s |" % (desk(k[0]), k[1], " | ".join(count(*clean_runs(cells[(k[0], k[1], b)])) if (k[0], k[1], b) in cells else "-" for b in builds)))
    L.append("")
    L += details("Per-test detail: what ran where", test_grid(TESTS, builds))
    L += limits_table([t for t in TESTS if t[1] in builds])
    if not single: L += ["## Outcomes (control `%s` v candidate, per cell)" % control,
          "- **WORKS** tested, both pass every criterion. **FIXED** control fails, candidate passes (significant). **STILL BROKEN** both fail the same criterion. **REGRESSED** control passes, candidate fails (significant).",
          "- **SUSPECT** candidate fails where control passes, too few runs to be sure. **NEEDS MORE RUNS** nothing failed but fewer than MINRUNS runs (or too few to be significant). **NOT MEASURABLE** this criterion cannot be observed here (NA). **NOT TESTED** the environment was not run (reason given).",
          "- NA / not tested is never a failure. One-sided exact Fisher test, alpha %s. Exit code 1 only if a candidate (%s) is REGRESSED." % (ALPHA, ", ".join(cand)), ""]
    # one build has no comparison: its outcome sections would print empty (#112)
    if not single: L += ["", "## Results per cell and criterion", "", "| desktop | where | screen | build | outcome | detail |", "|---|---|---|---|---|---|"]
    vs = []
    for k in sorted(outs, key=lambda k: (wms.index(k[0]), k[1], k[2])):
        wm, sc, b = k; o, d = outs[k]["cell"]
        if o == "NOT TESTED" and wm not in ran and False: continue
        if equiv_label and b == equiv_label and o in ("FIXED", "REGRESSED", "SUSPECT"): o = "DIFFERS"
        L.append("| %s | %s | %s | %s | %s | %s |" % (desk(wm), where(wm), sc, b, o, d)); vs.append("%s | %s | %s | %s = %s" % (desk(wm), where(wm), sc, b, o))
    L += host_section(cells, host_minruns)
    if single and SKIPS:   # a single-build set has no comparison table, so say here what was not tested and why
        L += ["", "## Not tested", ""] + ["- %s %s: **NOT TESTED** (%s)" % (desk(w_), sc_, why) for w_, sc_, b_, why in SKIPS if not w_.startswith("host")]
    if not single: L += ["", "## Machine-readable outcomes", "", "```"] + vs + ["```", "", regressions_line(len(bad), "Candidate cells")]
    L += ["", "Generated by uitest + verdict (python3 stdlib, deterministic). Centring tolerance %s px, MINRUNS %d (live desktop: %d). Rows: OS, then window manager and version, then session, as in the desktop matrix; live desktop last." % (tol, minruns, host_minruns or minruns)]
    open(outp, "w").write("\n".join(full_refs(L)) + "\n")
    print("\n".join(HL))
    if grid: print(grid)
    if single:
        n, bad_runs = LAST["measured"], LAST["regressed"]
        nt = len(LAST["not_tested"])
        print("Result: %d passed" % (n - bad_runs) + (", %d failed" % bad_runs if bad_runs else "")   # pytest style: counts, no "X of Y"
              + (", %d environment(s) not tested" % nt if nt else ""))
    else:   # each candidate cell counted once, by its overall outcome, as the headline counts them (#138)
        by_cell = lambda word: sum(1 for k in tested if k[2] in cand and outs[k]["cell"][0] == word)
        print("FINAL: %s, %d SUSPECT, %d NEEDS MORE RUNS" % (regressions_line(len(bad), "candidate cell(s)"), by_cell("SUSPECT"), by_cell("NEEDS MORE RUNS")))
    print(scope_line)
    return 1 if bad else 0


COVERAGE_DOC = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "docs", "coverage.md")
BEGIN, END = "<!-- desktop-matrix:begin (generated by `uitest coverage`, do not edit) -->", "<!-- desktop-matrix:end -->"


def coverage_rows(raws, envs):
    """The desktop matrix with what we run in place of results (✅ run, ❌ not run; #99), from raw files: a later file replaces an earlier one's data
    for every environment it has, and every environment in `envs` gets a row, with 'not run' where no file has it."""
    data, vers, never, tags = {}, {}, {}, {}
    for raw in raws:
        load(raw); tags.update(TAGS)
        got = {t[0] for t in TESTS}
        for w in got: data[w] = [(w, "all", t[2], t[3], t[4]) for t in TESTS if t[0] == w]; never.pop(w, None)   # every build counts
        for w_, sc_, b_, why in SKIPS:
            if why.startswith("hard failure: ") and w_ not in got: never[w_] = why[len("hard failure: "):]; data.pop(w_, None)
        vers.update(VERS)
    VERS.clear(); VERS.update(vers); TAGS.clear(); TAGS.update(tags)
    tests = [t for v in data.values() for t in v]
    rows = matrix.build_rows(tests, "all", [w for w in envs if where(w) == "docker"], describe, never, tags, all_columns=True)   # every column: the gaps show
    return rows, matrix.number_notes(rows, matrix.load_known(), coverage=True)


def write_coverage(doc, rows, notes, raws):
    """Replace the generated part of docs/coverage.md (between BEGIN and END). Returns an error message, or ''."""
    try: text = open(doc).read()
    except OSError as e: return "cannot read %s: %s" % (doc, e)
    if text.count(BEGIN) != 1 or text.count(END) != 1 or text.index(BEGIN) > text.index(END):
        return "%s needs one pair of markers, BEGIN then END, where the table goes:\n%s\n%s" % (doc, BEGIN, END)
    gen = [BEGIN, "", "From: %s." % ", ".join(os.path.basename(r) for r in raws), ""] + matrix.markdown(rows, notes, coverage=True) + [END]
    head, rest = text.split(BEGIN, 1)
    open(doc, "w").write(head + "\n".join(gen) + rest.split(END, 1)[1])
    return ""


def coverage_main(argv):
    """`uitest coverage RAW... [--doc PATH]`: write the coverage map's table into docs/coverage.md (#99). Exit 0 written, 2 on an error."""
    ap = argparse.ArgumentParser(prog="uitest.py coverage", description="Write the desktop matrix of what was tested into docs/coverage.md, "
                                 "from raw result files; a later file wins for the environments it has.")
    ap.add_argument("raws", nargs="+", metavar="RAW"); ap.add_argument("--doc", default=COVERAGE_DOC); ap.add_argument("--registry", default="")
    a = ap.parse_args(argv)
    missing = [r for r in a.raws if not os.path.isfile(r)]
    if missing: print("uitest coverage: no such raw file: %s" % ", ".join(missing), file=sys.stderr); return 2
    envs = registry.load(a.registry or None)[0]; set_registry(envs)
    rows, notes = coverage_rows(a.raws, [n for n, e in envs.items() if not e.headed])   # headed: a laptop with a display only
    err = write_coverage(a.doc, rows, notes, a.raws)
    if err: print("uitest coverage: " + err, file=sys.stderr); return 2
    print("Wrote the desktop matrix (%d rows) into %s" % (len(rows), a.doc)); return 0


def selftest():
    mk = lambda nfail, n: [dict(frame="0" if i < nfail else "1", focus="1", centred="1", exited="0") for i in range(n)]
    ok = lambda c, m: print(("ok   " if c else "FAIL ") + m) or c
    r = []
    r.append(ok(compare(mk(5, 5), mk(0, 5), 5)[0] == "FIXED", "5/5 fail v 0/5 fail, MINRUNS 5 -> FIXED"))
    r.append(ok(compare(mk(5, 5), mk(0, 5), 10)[0] == "INCONCLUSIVE", "5 runs, MINRUNS 10 -> INCONCLUSIVE"))
    r.append(ok(compare(mk(0, 5), mk(1, 5), 5)[0] == "UNCHANGED", "1/5 v 0/5 -> UNCHANGED (not REGRESSED)"))
    r.append(ok(compare(mk(0, 10), mk(5, 10), 10)[0] == "REGRESSED", "5/10 v 0/10 -> REGRESSED"))
    r.append(ok(compare(mk(10, 10), mk(0, 10), 10)[0] == "FIXED", "10/10 v 0/10 -> FIXED"))
    r.append(ok(compare(mk(0, 2), mk(2, 2), 2)[0] == "INCONCLUSIVE", "2 v 2 can never reach significance -> INCONCLUSIVE"))
    r.append(ok(equiv(mk(0, 10), mk(5, 10), 10)[0].startswith("DIFFERS"), "equivalence check never says REGRESSED"))
    r.append(ok(flaky(mk(3, 10)) and not flaky(mk(0, 10)) and not flaky(mk(10, 10)), "FLAKY marker"))
    na = lambda n: [dict(frame="NA", focus="NA", centred="0", dx="NA", exited="0") for _ in range(n)]
    r.append(ok(fails(na(4))["frame"] == (0, 0) and fails(na(4))["centred"] == (0, 0), "NA (incl. centred with dx=NA) is not counted"))
    r.append(ok(compare(mk(0, 10), na(10), 1)[0] == "NOT MEASURED", "all-NA -> NOT MEASURED"))
    co = lambda fa, na, fb, nb, m: crit_outcome(fa, na, fb, nb, m)[0]
    r.append(ok(co(0, 10, 0, 10, 10) == "WORKS", "0/10 v 0/10 -> WORKS"))
    r.append(ok(co(0, 5, 0, 5, 10) == "NEEDS MORE RUNS", "all passed but 5 < 10 runs -> NEEDS MORE RUNS"))
    r.append(ok(co(10, 10, 0, 10, 10) == "FIXED" and co(5, 5, 0, 5, 5) == "FIXED", "control fails, candidate passes -> FIXED"))
    r.append(ok(co(5, 5, 5, 5, 5) == "STILL BROKEN", "fails in both -> STILL BROKEN"))
    r.append(ok(co(0, 10, 5, 10, 10) == "REGRESSED", "0/10 v 5/10 -> REGRESSED"))
    r.append(ok(co(0, 3, 3, 3, 5) == "SUSPECT" and co(0, 5, 1, 5, 5) == "SUSPECT", "fails where control passes, too few runs -> SUSPECT"))
    r.append(ok(co(0, 0, 0, 5, 5) == "NOT MEASURABLE", "unobservable -> NOT MEASURABLE"))
    print("SELFTEST", "PASS" if all(r) else "FAIL"); return 0 if all(r) else 1

def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["--selftest"]: return selftest()
    ap = argparse.ArgumentParser(prog="uitest.py verdict"); ap.add_argument("raw"); ap.add_argument("out")
    ap.add_argument("--control", default="base"); ap.add_argument("--candidates", default=""); ap.add_argument("--minruns", type=int, default=10)
    ap.add_argument("--tol", default="40"); ap.add_argument("--equiv", default=""); ap.add_argument("--header", default="")
    ap.add_argument("--host-minruns", type=int, default=0); ap.add_argument("--brief", action="store_true"); ap.add_argument("--versions", default="")
    ap.add_argument("--registry", default="")
    ap.add_argument("--all-columns", action="store_true", help="desktop matrix: every column, 'not run' where nothing ran (to see the gaps)")
    ap.add_argument("--role", choices=("control", "candidate"), help="single-build report: this build's side of a comparison (#112)")
    ap.add_argument("--comparison", default="", help="with --role: the comparison report's name, results/<name>.md")
    ap.add_argument("--against", default="", help="with --role candidate: the control's label")
    a = ap.parse_args(argv)
    OPTIONS["all_columns"] = a.all_columns
    if a.registry:
        from . import registry
        set_registry(registry.load(a.registry or None)[0])
    hdr = open(a.header).read() if a.header else ""
    if a.versions:
        for ln in open(a.versions):
            if "=" in ln and not ln.startswith("#"): k, v = ln.strip().split("=", 1); FALLBACK[k] = v
    return report(a.raw, a.out, a.control, a.candidates, a.minruns, a.tol, a.equiv, a.out.rsplit("/", 1)[-1][:-3], hdr, a.host_minruns or None, a.brief,
                  a.role, a.comparison, a.against)


if __name__ == "__main__":
    sys.exit(main())
