"""Window-manager behaviour (issue 773): does the game window get a title bar, keyboard focus and a centred position in this environment
(X11 window managers, Wayland compositors, one or two monitors)? One launch is shared by the read-only checks; F12 gets its own launch.
Each test is one line: pick a check from oolite_ui_test_framework.pass_fail and enforce() it."""
import pytest

from oolite_ui_test_framework import pass_fail, scenarios
from oolite_ui_test_framework.pytest_helpers import enforce

pytestmark = pytest.mark.game


def _skip_if_random_placement(env_session):
    if env_session.env.random_placement:
        pytest.skip("NOT APPLICABLE: window position is not a supported feature here. On native Wayland a client cannot position its own "
                    "window, and %s places every new window at random; Oolite saves only its window size, never its position" % env_session.env.name)


@pytest.mark.once_per_build
def test_environment_started(env_session):
    """The display server and the WM / compositor came up (a failure to start is already a hard error in env_session)."""
    assert env_session.primary is not None or env_session.env.kind == "host", "no primary monitor reported"


def test_has_frame(launched_game):
    enforce(pass_fail.check_frame(launched_game))


def test_gets_focus(launched_game):
    enforce(pass_fail.check_focus(launched_game))


def test_splash_centred(launched_game, env_session):
    _skip_if_random_placement(env_session)
    enforce(pass_fail.check_splash_centred(launched_game))


def test_splash_has_no_title_bar(launched_game):
    """The borderless splash gets no title bar from the window manager, the compositor or libdecor (#94)."""
    enforce(pass_fail.check_splash_has_no_title_bar(launched_game))


def test_game_window_centred(launched_game, env_session):
    _skip_if_random_placement(env_session)
    enforce(pass_fail.check_window_centred(launched_game))


def test_saved_window_size_restored(launched_game, env_session):
    """The window opens at the windowed size saved in the game's settings, not the splash size (OoliteProject/oolite#775)."""
    if env_session.env.tiling: pytest.skip("NOT APPLICABLE: %s tiles windows, so it sets the size itself" % env_session.env.name)
    enforce(pass_fail.check_saved_size(launched_game, scenarios.window_size_for(env_session.primary)))


@pytest.mark.needs_toggle
@pytest.mark.needs_window_probe
@pytest.mark.needs_keys
def test_f12_toggle(fresh_game, env_session):
    enforce(pass_fail.check_f12_toggle(fresh_game.toggle(), random_placement=env_session.env.random_placement))


@pytest.mark.needs_toggle
@pytest.mark.needs_window_probe
@pytest.mark.needs_keys
@pytest.mark.saved_window_larger_than_screen
def test_f12_toggle_with_saved_window_larger_than_screen(fresh_game, env_session):
    """A player whose saved window is larger than the screen (e.g. moved to a smaller monitor): F12 must still toggle. How the window
    manager fits the oversized window differs between environments (#10: mutter maximises PR #774's window, see OoliteProject/oolite#775)."""
    enforce(pass_fail.check_f12_toggle(fresh_game.toggle(), random_placement=env_session.env.random_placement))
