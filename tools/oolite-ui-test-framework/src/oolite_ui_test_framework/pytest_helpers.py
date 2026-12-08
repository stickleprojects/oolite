"""Helpers for writing game tests: enforce() turns an (outcome, reason) check result into pytest pass / fail / skip."""
import pytest

from . import markers, pass_fail


def enforce(result, window=None):
    """Pass, fail or skip the test by a check's result. The window the check measured comes from the check (pass_fail's @measures), or
    from `window` for an ad hoc check (a Window or a list). It must be one the test declares in its ui marker, else the test fails with
    the fix: a test that measures the splash cannot be listed under the game window (#109). A test that declares several windows must
    say which one each untagged check measured."""
    outcome, reason = result
    info = markers.current()
    if info is not None:
        try: wins = markers.windows_arg(window) if window is not None else (getattr(result, "windows", None) or None)
        except markers.MarkerError as e: pytest.fail("enforce(window=...): %s" % e, pytrace=False)
        wins, why = markers.check_measured(info, wins)
        if why: pytest.fail("UI MARKER: " + why, pytrace=False)
        info.measured.extend(w for w in wins if w not in info.measured)
    if outcome == pass_fail.FAILED: pytest.fail(reason, pytrace=False)
    if outcome == pass_fail.SKIPPED: pytest.skip(reason)
