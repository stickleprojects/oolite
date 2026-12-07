"""The desktop matrix (#102) and the coverage map (#99): one row per desktop (OS | window manager | session), one column per check.

Both are built from a run's TEST lines. The report prints the matrix with results (3/3 ✅, 0/3 ❌, ➖ not applicable, ❓ not
measurable, "not run"), the terminal prints the same grid in plain text, and `uitest coverage RAW...` writes the same rows and columns
into docs/coverage.md with what was tested in place of results. Known issues come from known_issues.toml next to environments.toml:
each one marks its cells with a numbered note under the table."""
import os
import tomllib
from dataclasses import dataclass, field

# (column, window, the tests behind it). A check with several tests passes a run only if every one of them that ran passed.
CHECKS = (("splash no title bar", "splash", ("test_splash_has_no_title_bar",)),
          ("title bar", "game window", ("test_has_frame",)),
          ("focus", "game window", ("test_gets_focus",)),
          ("splash centred", "splash", ("test_splash_centred",)),
          ("game centred", "game window", ("test_game_window_centred",)),
          ("keys", "game window", ("test_title_menu_responds_to_keys",)),
          ("click", "game window", ("test_title_menu_item_can_be_clicked",)),
          ("F12", "game window", ("test_f12_toggle", "test_f12_toggle_with_saved_window_larger_than_screen")),
          ("saved size", "game window", ("test_saved_window_size_restored",)),
          ("renders", "game window", ("test_title_menu_is_displayed",)))
COLUMNS = tuple(c for c, _, _ in CHECKS)
WINDOWS = ("splash", "game window")

FAMILY_NAMES = {"gnome": "GNOME", "kwin": "KWin", "xfwm4": "Xfwm4", "openbox": "Openbox", "marco": "Marco", "muffin": "Muffin",
                "mutter": "Mutter", "sway": "Sway", "weston": "Weston"}
SESSION_NAMES = {"Wayland native": "Wayland"}
SESSION_ORDER = ("X11", "XWayland", "Wayland", "live desktop")

KNOWN_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "known_issues.toml")
SUPERSCRIPT = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")

PASS, FAIL, NA, NM, NOT_RUN = "pass", "fail", "na", "nm", "not run"
SYMBOL = {PASS: "✅", FAIL: "❌", NA: "➖", NM: "❓"}
WORD = {PASS: "PASS", FAIL: "FAIL", NA: "N/A", NM: "N/M"}
KEY_MD = ("**Key:** ✅ every run passed · ❌ at least one run failed · ➖ not applicable (not a feature there) · "
          "❓ not measurable (a gap in the test tools) · not run: the environment or the test did not run · "
          "`3/3` = runs passed / runs measured · ¹ ² … = see the notes under the table")
KEY_TEXT = ("Key: 3/3 (PASS) = runs passed / runs measured, every run passed; 0/3 (FAIL) = at least one run failed; "
            "N/A = not applicable there; N/M = not measurable (a gap in the test tools); [1] = see the notes below")
KEY_COVERAGE = ("**Key:** tested = the check ran and its result counted · ➖ not applicable (not a feature there) · "
                "❓ not measurable (a gap in the test tools) · not run: no data for it yet · ¹ ² … = see the notes under the table")


class KnownIssuesError(ValueError):
    pass


@dataclass
class Cell:
    state: str                 # PASS | FAIL | NA | NM | NOT_RUN
    passed: int = 0
    runs: int = 0
    reason: str = ""           # why it was not measured (the skip reason), for NA / NM / NOT_RUN
    note: int = 0              # number of the note under the table, 0 = none

    def markdown(self, coverage=False):
        sup = str(self.note).translate(SUPERSCRIPT) if self.note else ""
        if self.state in (PASS, FAIL): body = "tested" if coverage else "%d/%d %s" % (self.passed, self.runs, SYMBOL[self.state])
        else: body = SYMBOL.get(self.state, "not run")
        return body + (" " + sup if sup else "")

    def text(self):
        body = "%d/%d (%s)" % (self.passed, self.runs, WORD[self.state]) if self.state in (PASS, FAIL) else WORD.get(self.state, "not run")
        return body + (" [%d]" % self.note if self.note else "")


@dataclass
class Row:
    os: str
    wm: str
    session: str
    env: str                   # the environment name in environments.toml (the raw files' wm=)
    cells: dict = field(default_factory=dict)   # column -> Cell

    def key(self):
        s = SESSION_ORDER.index(self.session) if self.session in SESSION_ORDER else len(SESSION_ORDER)
        return (self.os.lower(), self.wm.lower(), s, self.env)


def wm_name(family, version=""):
    """'kwin', '5.27.5' -> 'KWin 5.27.5'."""
    name = FAMILY_NAMES.get(family, family[:1].upper() + family[1:])
    return ("%s %s" % (name, version)).strip() if version and version not in ("?", "unknown") else name


def session_name(session):
    return SESSION_NAMES.get(session, session)


def cell_for(outcomes, tests):
    """outcomes: [(test, outcome, reason)] of one environment and build, in file order. -> Cell for a check made of `tests`.
    The n-th line of each test is the n-th run (a run writes each test once), so a check with two tests pairs them run by run."""
    per = {t: [(o, r) for tt, o, r in outcomes if tt == t] for t in tests}
    runs = max((len(v) for v in per.values()), default=0)
    passed = measured = 0
    for i in range(runs):
        got = [per[t][i][0] for t in tests if i < len(per[t]) and per[t][i][0] != "skipped"]
        if got: measured += 1; passed += all(o == "passed" for o in got)
    if measured: return Cell(PASS if passed == measured else FAIL, passed, measured)
    reasons = [r for t in tests for o, r in per[t] if r]
    for prefix, state in (("NOT APPLICABLE", NA), ("NOT MEASURABLE", NM)):
        hit = [r for r in reasons if r.startswith(prefix)]
        if hit: return Cell(state, reason=hit[0])
    return Cell(NOT_RUN, reason=reasons[0] if reasons else "")


def build_rows(tests, build, envs, describe, never_ran=()):
    """tests: [(env, build, test, outcome, reason)] (report.TESTS). envs: the environments to show, in any order.
    describe(env) -> (os, window manager, session). never_ran: {env: reason} for environments with no TEST lines (a HARD line)."""
    rows = []
    for env in envs:
        mine = [(t, o, r) for e, b, t, o, r in tests if e == env and b == build]
        os_, wm, ses = describe(env)
        row = Row(os_, wm, ses, env)
        for col, _, names in CHECKS:
            row.cells[col] = cell_for(mine, names) if mine else Cell(NOT_RUN, reason=dict(never_ran).get(env, "no results"))
        rows.append(row)
    return sorted(rows, key=Row.key)


def load_known(path=None):
    """known_issues.toml -> [{envs, check, link, note}]. Validated: the check must be a column, envs a non-empty list."""
    p = path or KNOWN_PATH
    if not os.path.exists(p): return []
    with open(p, "rb") as f: data = tomllib.load(f)
    out = []
    for i, k in enumerate(data.get("issue", []), 1):
        where = "known_issues.toml issue %d" % i
        if k.get("check") not in COLUMNS: raise KnownIssuesError("%s: check must be one of: %s" % (where, ", ".join(COLUMNS)))
        if not (isinstance(k.get("envs"), list) and k["envs"] and all(isinstance(e, str) for e in k["envs"])):
            raise KnownIssuesError("%s: envs must be a list of environment names from environments.toml" % where)
        if not k.get("note"): raise KnownIssuesError("%s: needs a note (what goes wrong and why)" % where)
        extra = set(k) - {"envs", "check", "link", "note"}
        if extra: raise KnownIssuesError("%s: unknown key(s) %s" % (where, ", ".join(sorted(extra))))
        out.append({"envs": k["envs"], "check": k["check"], "link": k.get("link", ""), "note": k["note"]})
    return out


def link_label(link):
    """'https://github.com/stickleprojects/oolite/issues/106' -> '#106' (this repository); another repository's issue keeps its name."""
    parts = link.rstrip("/").split("/")
    if len(parts) >= 7 and parts[2] == "github.com" and parts[5] in ("issues", "pull"):
        return ("#" if parts[3:5] == ["stickleprojects", "oolite"] else "%s/%s#" % (parts[3], parts[4])) + parts[6]
    return link


def number_notes(rows, known, coverage=False):
    """Mark every failed, not applicable or not measurable cell with a note: its known issue if there is one, else (not applicable /
    not measurable) the test's own reason. In the coverage map (no results) only the not applicable and not measurable cells get one.
    Notes are numbered in table order. -> [(note text, link)], note n at index n-1."""
    notes = []
    def num(text):
        if text not in notes: notes.append(text)
        return notes.index(text) + 1
    for row in rows:
        for col in COLUMNS:
            c = row.cells[col]
            if c.state in (PASS, NOT_RUN) or (coverage and c.state == FAIL): continue
            k = next((k for k in known if k["check"] == col and row.env in k["envs"]), None)
            if k: c.note = num((k["note"], k["link"]))
            elif c.state in (NA, NM) and c.reason: c.note = num((c.reason, ""))
    return notes


def markdown(rows, notes, coverage=False):
    """The table with its key above and the notes below, as markdown lines."""
    L = [KEY_COVERAGE if coverage else KEY_MD, "",
         "| OS | Window manager | Session | " + " | ".join(COLUMNS) + " |", "|---|---|---|" + ":-:|" * len(COLUMNS)]
    L += ["| %s | %s | %s | %s |" % (r.os, r.wm, r.session, " | ".join(r.cells[c].markdown(coverage) for c in COLUMNS)) for r in rows]
    if notes: L += ["", "**Notes**", ""] + ["%s %s%s  " % (str(i).translate(SUPERSCRIPT), n, " ([%s](%s))" % (link_label(k), k) if k else "")
                                              for i, (n, k) in enumerate(notes, 1)]
    return L + [""]


def text(rows, notes):
    """The same grid in plain text for the terminal: aligned columns, [n] for the notes."""
    head = ["OS", "Window manager", "Session"] + list(COLUMNS)
    body = [[r.os, r.wm, r.session] + [r.cells[c].text() for c in COLUMNS] for r in rows]
    w = [max(len(x[i]) for x in [head] + body) for i in range(len(head))]
    fmt = lambda cells: "  ".join(x.ljust(w[i]) for i, x in enumerate(cells)).rstrip()
    return "\n".join(["Desktop matrix. " + KEY_TEXT, fmt(head)] + [fmt(b) for b in body] +
                     ["[%d] %s%s" % (i, n, " (%s)" % link_label(k) if k else "") for i, (n, k) in enumerate(notes, 1)])


def windows_measured(test_names):
    """'splash (splash no title bar, splash centred); game window (title bar, ...)' for the checks with a measured test."""
    names = set(test_names)
    parts = []
    for win in WINDOWS:
        cols = [c for c, w, ts in CHECKS if w == win and any(t in names or t[5:] in names for t in ts)]
        if cols: parts.append("%s (%s)" % (win, ", ".join(cols)))
    return "; ".join(parts)
