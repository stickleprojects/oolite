"""The desktop matrix (#102) and the coverage map (#99): one row per desktop (OS | window manager | session), one column per check.

Both are built from a run's TEST lines. Each TEST line names its column and the window(s) it measured (column=f12 window=main, set by
the tests' ui markers, see markers.py, #109), so the columns come from the data: mark a test and run it, and its column appears, in
markers.Column order; a test with no column goes in "other" (UNCLASSIFIED). Old raw files have no column=: their tests are read with LEGACY,
the fixed mapping the matrix had before (with F12 split in two, and the launch and precondition tests in their new columns), and any
other test in them is left out, as it was. The report prints the matrix with results (3/3 ✅, 0/3 ❌, ➖ not applicable, ❓ not
measurable, "not run"), the terminal prints the same grid in plain text, and `uitest coverage RAW...` writes the same rows and columns
into docs/coverage.md with what we run in place of results (✅ run, ❌ not run). Known issues come from known_issues.toml next to environments.toml:
each one marks its cells with a numbered note under the table."""
import os
import tomllib
from dataclasses import dataclass, field

from .markers import Column, Window, MarkerError, parse_column

# Raw files written before #109 (no column= / window= on their TEST lines): test -> (column, windows), the mapping the matrix had then,
# with F12 split in two (#10). A column with several tests passes a run only if every one of them that ran passed.
LEGACY = {"test_splash_has_no_title_bar": (Column.SPLASH_NO_TITLE_BAR, (Window.SPLASH,)),
          "test_has_frame": (Column.TITLE_BAR, (Window.MAIN,)),
          "test_gets_focus": (Column.FOCUS, (Window.MAIN,)),
          "test_splash_centred": (Column.SPLASH_CENTRED, (Window.SPLASH,)),
          "test_game_window_centred": (Column.GAME_CENTRED, (Window.MAIN,)),
          "test_title_menu_responds_to_keys": (Column.KEYS, (Window.MAIN,)),
          "test_title_menu_item_can_be_clicked": (Column.CLICK, (Window.MAIN,)),
          "test_f12_toggle": (Column.F12, (Window.MAIN,)),
          "test_f12_toggle_with_saved_window_larger_than_screen": (Column.F12_LARGER_THAN_SCREEN, (Window.MAIN,)),
          "test_saved_window_size_restored": (Column.SAVED_SIZE, (Window.MAIN,)),
          "test_title_menu_is_displayed": (Column.RENDERS, (Window.MAIN,)),
          # not in the matrix before #109, but they ran: their columns, so an old file does not show them as "not run"
          **{t: (Column.LAUNCH, ()) for t in ("test_appimage_is_executable_file", "test_game_launches")},
          **{t: (Column.PRECONDITIONS, ()) for t in ("test_environment_started", "test_input_tool_present", "test_fake_input_offered",
                                                      "test_key_repeat_off", "test_screenshot_support", "test_render_device",
                                                      "test_window_fits_screen", "test_window_size_as_requested")}}
COLUMNS = tuple(Column)


def group_heads(cols):
    """The group row over the columns: the group's name over its first column, '' over the rest of it."""
    return [c.group if i == 0 or cols[i - 1].group != c.group else "" for i, c in enumerate(cols)]

FAMILY_NAMES = {"gnome": "GNOME", "kwin": "KWin", "xfwm4": "Xfwm4", "openbox": "Openbox", "marco": "Marco", "muffin": "Muffin",
                "mutter": "Mutter", "sway": "Sway", "weston": "Weston"}
SESSION_NAMES = {"Wayland native": "Wayland"}
SESSION_ORDER = ("X11", "XWayland", "Wayland", "live desktop")

KNOWN_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "known_issues.toml")
SUPERSCRIPT = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")

PASS, FAIL, NA, NM, NOT_RUN = "pass", "fail", "na", "nm", "not run"
SYMBOL = {PASS: "✅", FAIL: "❌", NA: "➖", NM: "❓"}
WORD = {PASS: "PASS", FAIL: "FAIL", NA: "N/A", NM: "N/M"}
KEY_MD = ("✅ every run passed", "❌ at least one run failed", "➖ not applicable (not a feature there)",
          "❓ not measurable (a gap in the test tools)", "not run: the environment or the test did not run", "`3/3` = runs passed / runs measured",
          "¹ ² … = see the notes under the table")
KEY_TEXT = ("Key: 3/3 (PASS) = runs passed / runs measured, every run passed; 0/3 (FAIL) = at least one run failed; "
            "N/A = not applicable there; N/M = not measurable (a gap in the test tools); [1] = see the notes below")
KEY_COVERAGE = ("✅ we run this check here", "❌ we do not run it here yet", "➖ not applicable (not a feature there)",
                "❓ not measurable (a gap in the test tools)", "¹ ² … = see the notes under the table")


class KnownIssuesError(ValueError):
    pass


@dataclass
class Cell:
    state: str                 # PASS | FAIL | NA | NM | NOT_RUN
    passed: int = 0
    runs: int = 0
    reason: str = ""           # why it was not measured (the skip reason), for NA / NM / NOT_RUN
    note: int = 0              # number of the note under the table, 0 = none
    tests: int = 0             # how many tests the column has (more than one: a failure names the test that failed)
    failures: list = field(default_factory=list)   # [(test, runs failed, runs measured, first reason)] for each test that failed

    def markdown(self, coverage=False):
        sup = str(self.note).translate(SUPERSCRIPT) if self.note else ""
        if self.state in (PASS, FAIL): body = "✅" if coverage else "%d/%d %s" % (self.passed, self.runs, SYMBOL[self.state])
        else: body = SYMBOL.get(self.state, "❌" if coverage else "not run")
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
    cells: dict = field(default_factory=dict)   # Column -> Cell, in column order

    def key(self):
        s = SESSION_ORDER.index(self.session) if self.session in SESSION_ORDER else len(SESSION_ORDER)
        return (self.os.lower(), self.wm.lower(), s, self.env)


def wm_name(family, version=""):
    """'kwin', '5.27.5' -> 'KWin 5.27.5'."""
    name = FAMILY_NAMES.get(family, family[:1].upper() + family[1:])
    return ("%s %s" % (name, version)).strip() if version and version not in ("?", "unknown") else name


def session_name(session):
    return SESSION_NAMES.get(session, session)


def parse_windows(text):
    """'splash,main' (a TEST line's window=) -> (Window.SPLASH, Window.MAIN); '-' or '' -> (); an unknown name is left out."""
    names = set((text or "").split(","))
    return tuple(w for w in Window if w.value in names)


def tag_of(test, tags=None):
    """(Column, windows) of a test: from its TEST lines' column= / window= (tags: test -> (column, window) text), else LEGACY;
    None for an old raw file's test the matrix never showed. A column this code does not know goes in UNCLASSIFIED."""
    if tags and test in tags:
        col, win = tags[test]
        try: c = Column(col)
        except ValueError: c = Column.UNCLASSIFIED
        return c, parse_windows(win)
    return LEGACY.get(test)


def column_tests(test_names, tags=None, all_columns=False):
    """{Column: [tests]} in column order: the columns that have a test here, or every column (all_columns, to see the gaps).
    UNCLASSIFIED shows only when some test is in it: it is a home for untagged tests, not a check that can have a gap."""
    out = {c: [] for c in Column}
    for t in dict.fromkeys(test_names):
        tg = tag_of(t, tags)
        if tg: out[tg[0]].append(t)
    return {c: ts for c, ts in out.items() if ts or (all_columns and c != Column.UNCLASSIFIED)}


def cell_for(outcomes, tests):
    """outcomes: [(test, outcome, reason)] of one environment and build, in file order. -> Cell for a column made of `tests`.
    The n-th line of each test is the n-th run (a run writes each test once), so a column with two tests pairs them run by run."""
    per = {t: [(o, r) for tt, o, r in outcomes if tt == t] for t in tests}
    runs = max((len(v) for v in per.values()), default=0)
    passed = measured = 0
    for i in range(runs):
        got = [per[t][i][0] for t in tests if i < len(per[t]) and per[t][i][0] != "skipped"]
        if got: measured += 1; passed += all(o == "passed" for o in got)
    if measured:
        fails = []
        for t in tests:
            m = [(o, r) for o, r in per[t] if o != "skipped"]; f = [r for o, r in m if o == "failed"]
            if f: fails.append((t, len(f), len(m), next((r for r in f if r), "")))
        return Cell(PASS if passed == measured else FAIL, passed, measured, tests=len(tests), failures=fails)
    reasons = [r for t in tests for o, r in per[t] if r]
    for prefix, state in (("NOT APPLICABLE", NA), ("NOT MEASURABLE", NM)):
        hit = [r for r in reasons if r.startswith(prefix)]
        if hit: return Cell(state, reason=hit[0])
    return Cell(NOT_RUN, reason=reasons[0] if reasons else "")


def build_rows(tests, build, envs, describe, never_ran=(), tags=None, all_columns=False):
    """tests: [(env, build, test, outcome, reason)] (report.TESTS). envs: the environments to show, in any order.
    describe(env) -> (os, window manager, session). never_ran: {env: reason} for environments with no TEST lines (a HARD line).
    tags: test -> (column, window) text from the TEST lines (report.TAGS). all_columns: every Column, "not run" where nothing ran."""
    cols = column_tests([t for _, b, t, _, _ in tests if b == build], tags, all_columns)
    rows = []
    for env in envs:
        mine = [(t, o, r) for e, b, t, o, r in tests if e == env and b == build]
        os_, wm, ses = describe(env)
        row = Row(os_, wm, ses, env)
        for col, names in cols.items():
            row.cells[col] = cell_for(mine, names) if mine and names else Cell(NOT_RUN, reason=dict(never_ran).get(env, "no results") if not mine else "")
        rows.append(row)
    return sorted(rows, key=Row.key)


def load_known(path=None):
    """known_issues.toml -> [{envs, columns, link, note}]. Validated: check must name a column (its Column name, e.g. "F12_LARGER_THAN_SCREEN",
    or its label) or be a list of them, envs a non-empty list."""
    p = path or KNOWN_PATH
    if not os.path.exists(p): return []
    with open(p, "rb") as f: data = tomllib.load(f)
    out = []
    for i, k in enumerate(data.get("issue", []), 1):
        where = "known_issues.toml issue %d" % i
        chk = k.get("check"); chk = chk if isinstance(chk, list) else [chk]
        try: cols = tuple(parse_column(c) for c in chk if isinstance(c, str))
        except MarkerError: cols = ()
        if not chk or len(cols) != len(chk): raise KnownIssuesError("%s: check must be one of: %s (or a list of them)" % (where, ", ".join(c.name for c in Column)))
        if not (isinstance(k.get("envs"), list) and k["envs"] and all(isinstance(e, str) for e in k["envs"])):
            raise KnownIssuesError("%s: envs must be a list of environment names from environments.toml" % where)
        if not k.get("note"): raise KnownIssuesError("%s: needs a note (what goes wrong and why)" % where)
        extra = set(k) - {"envs", "check", "link", "note"}
        if extra: raise KnownIssuesError("%s: unknown key(s) %s" % (where, ", ".join(sorted(extra))))
        out.append({"envs": k["envs"], "columns": cols, "link": k.get("link", ""), "note": k["note"]})
    return out


def link_label(link):
    """'https://github.com/stickleprojects/oolite/issues/106' -> '#106' (this repository); another repository's issue keeps its name."""
    parts = link.rstrip("/").split("/")
    if len(parts) >= 7 and parts[2] == "github.com" and parts[5] in ("issues", "pull"):
        return ("#" if parts[3:5] == ["stickleprojects", "oolite"] else "%s/%s#" % (parts[3], parts[4])) + parts[6]
    return link


def failed_tests_note(col, cell):
    """The note on a failing column that has several tests: which test failed, in how many runs, and why."""
    def one(t, f, m, r):
        why = (r[:150] + "…") if len(r) > 150 else r
        return "`%s` failed in %d of %d runs%s" % (t[5:] if t.startswith("test_") else t, f, m, " (%s)" % why if why else "")
    return "%s: %s" % (col.full_name, "; ".join(one(*x) for x in cell.failures))


def number_notes(rows, known, coverage=False):
    """Mark every failed, not applicable or not measurable cell with a note: its known issue if there is one, else (not applicable /
    not measurable) the test's own reason, else (a failure in a column with several tests) which test failed. In the coverage map (no
    results) only the not applicable and not measurable cells get one. Notes are numbered in table order. -> [(note text, link)], note n
    at index n-1."""
    notes = []
    def num(text):
        if text not in notes: notes.append(text)
        return notes.index(text) + 1
    for row in rows:
        for col, c in row.cells.items():
            if c.state in (PASS, NOT_RUN) or (coverage and c.state == FAIL): continue
            k = next((k for k in known if col in k["columns"] and row.env in k["envs"]), None)
            if k: c.note = num((k["note"], k["link"]))
            elif c.state in (NA, NM) and c.reason: c.note = num((c.reason, ""))
            elif c.state == FAIL and c.tests > 1 and c.failures: c.note = num((failed_tests_note(col, c), ""))
    return notes


def columns_of(rows):
    return list(rows[0].cells) if rows else []


def key_table(items):
    """The key as a two-column table, two entries a row."""
    items = list(items) + [""] * (len(items) % 2)
    return ["| Key | |", "|---|---|"] + ["| %s | %s |" % (items[i], items[i + 1]) for i in range(0, len(items), 2)]


def markdown(rows, notes, coverage=False):
    """The table with its key above and the notes below, as markdown lines."""
    cols = columns_of(rows)
    # Markdown has no two-row header: the group (start, splash, game window) is the header, the column's own name is the first row.
    L = key_table(KEY_COVERAGE if coverage else KEY_MD) + ["",
         "| OS | Window manager | Session | " + " | ".join(group_heads(cols)) + " |", "|---|---|---|" + ":-:|" * len(cols),
         "| | | | " + " | ".join("**%s**" % c.label for c in cols) + " |"]
    L += ["| %s | %s | %s | %s |" % (r.os, r.wm, r.session, " | ".join(r.cells[c].markdown(coverage) for c in cols)) for r in rows]
    if notes: L += ["", "**Notes**", ""] + ["%s %s%s  " % (str(i).translate(SUPERSCRIPT), n, " ([%s](%s))" % (link_label(k), k) if k else "")
                                              for i, (n, k) in enumerate(notes, 1)]
    L += ["", "| Column | What it checks |", "|---|---|"] + ["| %s | %s |" % (c.full_name, c.description) for c in cols]
    return L + [""]


def text(rows, notes):
    """The same grid in plain text for the terminal: aligned columns, [n] for the notes."""
    cols = columns_of(rows)
    groups = ["", "", ""] + group_heads(cols)
    head = ["OS", "Window manager", "Session"] + [c.label for c in cols]
    body = [[r.os, r.wm, r.session] + [r.cells[c].text() for c in cols] for r in rows]
    w = [max(len(x[i]) for x in [groups, head] + body) for i in range(len(head))]
    fmt = lambda cells: "  ".join(x.ljust(w[i]) for i, x in enumerate(cells)).rstrip()
    return "\n".join(["Desktop matrix. " + KEY_TEXT, fmt(groups), fmt(head)] + [fmt(b) for b in body] +
                     ["Columns: " + "; ".join("%s = %s" % (c.full_name, c.description) for c in cols)] +
                     ["[%d] %s%s" % (i, n, " (%s)" % link_label(k) if k else "") for i, (n, k) in enumerate(notes, 1)])


def windows_of(test_names, tags=None):
    """{Window: [Column]} for the measured tests: which window each column's tests measured, in Window and Column order."""
    names = ["test_" + n if not n.startswith("test_") else n for n in test_names]
    got = {}
    for t in names:
        tg = tag_of(t, tags)
        for w in tg[1] if tg else ():
            got.setdefault(w, set()).add(tg[0])
    return {w: [c for c in Column if c in got[w]] for w in Window if w in got}


def windows_measured(test_names, tags=None):
    """'splash (no title bar, centred); game window (title bar, ...)' for the columns with a measured test."""
    return "; ".join("%s (%s)" % (w.label, ", ".join(c.label for c in cols)) for w, cols in windows_of(test_names, tags).items())
