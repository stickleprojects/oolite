# oolite-ui-test-framework

The tool behind the Oolite UI tests: the `uitest` command, the Docker images, the list of test environments and the pytest plugin the
tests are written with.

**New here? Start with [`tests/ui/README.md`](../../tests/ui/README.md).** It explains the kinds of test run and which command to use.
This page is the reference: every option, the output files, exit codes, adding an environment, writing tests, and how it works.

The host needs only **python3 3.11 or newer (standard library)** and **Docker** (host mode also makes a venv of its own with pytest, see
[Host mode](#host-mode)); pytest, python-xlib and the window managers live in
pinned Docker images. `uitest` is plain stdlib Python, so it can later be hooked into `mk.sh` or CI.

## What is in this folder

| Path | What it is |
|---|---|
| `uitest` | the command |
| `run_unattended.sh` | the full comparison, unattended: every environment x screen x build, resumable (see [Unattended runs](#unattended-runs-run_unattendedsh)) |
| [`LESSONS.md`](LESSONS.md) | what we learnt making the tests reliable: each environment quirk, its cause and fix (read before "fixing" something odd; add to it) |
| `environments.toml` | the test environments: one `[env.<name>]` table per window manager or compositor |
| `known_issues.toml` | the known issues the desktop matrix marks with a numbered note: environment, column (`check`), issue link and note (#102) |
| [`docs/coverage.md`](docs/coverage.md) | **what the tests cover**: the desktop matrix of what was tested where, the windows, builds and OSes, and the issue for each gap (#99) |
| [`stages/`](stages/README.md) | the steps of a run (start the desktop, launch, observe, collect, tidy up) as scripts you can run by hand in a container: `uitest stages shell` / `uitest stages run` (#80; Ubuntu 26.04 GNOME Wayland so far). Every desktop has `observe.sh`, which shows the game window as the tests see it |
| `docker/` | one Dockerfile per family of environments (see its README) |
| `src/oolite_ui_test_framework/` | the framework itself (see its README) |
| `tests/` | the framework's own offline tests (see its README) |
| `examples/` | an example report |
| `docs/` | investigations the tests were built for, e.g. [`773-splash-window-investigation.md`](docs/773-splash-window-investigation.md) (upstream PR #774), coverage write-ups, e.g. [`weston.md`](docs/weston.md), and [`investigating.md`](docs/investigating.md): is this bug ours or a library's? |
| `investigate/` | the scripts that guide uses: fetch a CI AppImage, swap one library in an AppImage, look inside weston while the game starts |
| `results/` | where runs write their results (not in git) |

The tests of the game are in [`tests/ui/`](../../tests/ui/) at the repo root.

## Running

Three layers, each usable on its own:

1. **Tests**: pytest with the plugin, against **one** AppImage in **one** environment. Runs inside the Docker images; it knows nothing
   about other builds: `pytest tests/ui --ui-env marco --ui-app=/app/Oolite.AppImage --ui-label mine`.
2. **Run** (`uitest run`): the coordinator. Tests one AppImage in every requested environment x screen and writes one **result set**
   (`results/<name>.raw` with a `SET` header line naming the AppImage, its label, sha256, build date, environments and tool version,
   plus `.md`, `-env.txt`, `.shots/`, `.logs/`). It never compares.
3. **Compare** (`uitest compare`): takes saved result sets, one as the control, and gives the verdicts (FIXED, REGRESSED, ...).

        ./uitest.py run base:/path/Base.AppImage --name base            # one result set per build ...
        ./uitest.py run fix:/path/Fix.AppImage --name fix
        ./uitest.py compare --control results/base --candidate results/fix   # ... compared afterwards (results/compare-<date>-fix.md)
        ./uitest.py base:/path/Base.AppImage fix:/path/Fix.AppImage        # shorthand: run each build, then compare; the first is the control
        ./uitest.py --list                                                  # the environments
        ./uitest.py coverage results/<full run>.raw                         # what was tested where, into docs/coverage.md
        ./uitest.py tests                                                   # each test's matrix column, windows and smoke flag, and where each was set

Each build is `label:path`. Every run needs `--desc`; it is left out of the examples on this page. The shorthand with several builds
writes `results/<name>-<label>.*` per build and the comparison as `results/<name>.*`. Each build's own report starts with a line naming its side, control or candidate, and linking the
comparison, so the control's failures are not read as new ones (#112). `uitest compare` takes `--candidate` more than
once, `--report PATH`, `--desc`, `--minruns`, `--strict` and `-q`; a result set is given as `results/<name>` or `results/<name>.raw`.

| Option | What it does |
|---|---|
| `--desc TEXT` / `--desc-file PATH` | **required**: what the run is for; shown as Purpose at the top of the report |
| `--name NAME` | name of the result files (`results/NAME.*`); default `uitest-<date>-<label>` (`uitest-<date>-<candidates>` for the shorthand) |
| `--note LABEL=TEXT` | a note for one build in the report's Builds table (repeatable) |
| `--source LABEL=TEXT` | where one build's AppImage came from (a release, a CI run, a URL), shown in the report's Evidence (repeatable). Default: what `uitest fetch` wrote next to the AppImage (`<AppImage>.source.json`), else "a local file", without its path |
| `--env A,B` | environments to run (default: the six X11 window managers; `./uitest.py --list` shows all) |
| `--wayland` | also the headless Wayland compositors |
| `--host` | also your own desktop (see [Host mode](#host-mode)); `--env ""` runs only that |
| `--toggle` | also run the F12 fullscreen round trip |
| `--tests a,b` | only these tests (the `test_` prefix is optional); the report then says PARTIAL RUN |
| `--quick` | smoke preset: 1 run, first screen size, only `game_launches,title_menu_is_displayed` unless `--tests` is given |
| `--columns F12,KEYS` / `--windows splash` | only the tests in these desktop-matrix columns / that declare one of these windows (names from `uitest tests`; see [Add a test](#add-a-test)) |
| `--all-columns` | the report's desktop matrix shows every column, `not run` where nothing ran, to see the gaps (default: only columns with results) |
| `--runs N` | runs per environment and build (default 10); `--host-runs N` for your desktop (default 5) |
| `--screens WxH,2head` | screen sizes (default `3840x1080`; `2head` = two 1920x1080 monitors) |
| `-q` | print only `PASS` or `FAIL`; errors go to stderr; the report files are still written |
| `--strict` | SUSPECT and STILL BROKEN also count as FAIL |
| `--control L` / `--candidates L,M` / `--equiv L` | who is compared with whom (default: first build is the control, the rest are candidates); an `--equiv` build is expected to behave like the control, so differences show as DIFFERS |
| `--minruns N` / `--tol PX` | runs needed for a verdict (default 10) / centring tolerance in pixels (default 40) |
| `--out DIR` / `--report PATH` | results directory / exact report path (the other files take the same stem) |
| `--report-only RAW` | re-make a report from an existing `.raw` file, e.g. with another `--tol`, without re-running. A raw file of one build is reported as that build; give `--control` for a comparison |
| `--cell-timeout MIN` | stop a Docker environment x screen that runs longer than MIN minutes, write a HARD line (the report lists it), keep the runs it finished and go on to the next (default 0 = no limit) |
| `--no-prompt` | host mode: do not ask questions; unanswerable checks are recorded as not tested |

Images are built on first use (1-2 GB each, a few minutes; the build log goes into the results directory). AppImages run with
`APPIMAGE_EXTRACT_AND_RUN=1`, so FUSE is not needed. Without Docker, Docker environments are reported as "not available"; `--host`
still works.

**Headed KWin.** `--env kwin-xwayland-headed` runs KWin as a window on your desktop (the GPU and your X display are passed into the
container), so screenshots include KWin's own title bars; the F12 test saves before / fullscreen / after screenshots. It is not part of
`--wayland`. Do not touch the mouse or keyboard while it runs.

## Unattended runs (`run_unattended.sh`)

For the full comparison, which takes many hours (#14), start it and leave it:

        ./run_unattended.sh                                         # defaults: stock vs pr774, every environment, 5 runs, --toggle
        tail -f results/unattended-<date>/run.log                   # progress
        OUT=results/unattended-20261029-2200 ./run_unattended.sh    # the same folder again resumes: finished cells are not rerun

It runs three stages: a 1-run `--quick` smoke per environment and build, then every build x environment x screen with `--toggle`, then
one result set per build (`<OUT>/<label>.raw` and `.md`) and the comparison (`<OUT>/compare.md`). Settings are environment variables:

| Variable | Default | What it is |
|---|---|---|
| `BUILDS` | `stock:appimages/stock.AppImage pr774:appimages/pr774.AppImage` | `label:path` builds, space separated; the first is the control |
| `RUNS` | 5 | runs per cell |
| `X11_ENVS` / `WAYLAND_ENVS` | the six X11 window managers / the eight headless Wayland environments | environments to run |
| `X11_SCREENS` / `WAYLAND_SCREENS` | `3840x1080 2head 1920x1080` / `3840x1080 1920x1080` | screen sizes (the headless compositors have one output, so no `2head`) |
| `CELL_TIMEOUT` | 60 | minutes one environment x screen may take (`--cell-timeout`) |
| `SMOKE` | 1 | 0 skips the smoke stage |
| `OUT` | `results/unattended-<date-time>` | results folder; relative paths are relative to this folder |
| `DESC` | a summary of the settings | the reports' Purpose |

**What it does so that it does not stop part-way**
- Each build x environment x screen is its own `uitest run`: a crash or hang loses that cell only, and the next one starts.
- uitest stops a container that runs past `CELL_TIMEOUT` and records a HARD line, and `timeout` stops a uitest that hangs anyway
  (`CELL_TIMEOUT` + 10 min). Nothing is fatal: the script has no `set -e` and does not stop on a failed cell.
- One row per finished cell in `<OUT>/cells.tsv` (build, environment, screen, uitest's exit code, minutes). rc 0 = passed, 1 = a test
  failed (a measurement, not a problem with the run); anything else, or "TIMED OUT" in `run.log`, is worth a look.
- Run it again with the same `OUT` after an interruption: cells with results are skipped; a cell that timed out before its first run
  is tried again. To redo a cell, delete its `<OUT>/cells/<label>-<env>-<screen>.raw`.

**What you need to look after**
- **Screensaver and screen lock: nothing to do.** Every environment runs inside Docker on its own virtual display (Xvfb for the X11
  window managers, headless compositors for Wayland); the game never draws on your screen, so blanking or locking it changes nothing.
  Host mode and the headed KWin environment, the only ones that use your desktop, are not part of this script.
- **Sleep, idle suspend and closing the lid: handled.** The script holds a `systemd-inhibit` lock (`idle:sleep:handle-lid-switch`) for
  the whole run; `systemd-inhibit --list` shows it as `uitest`. Without `systemd-inhibit` (or without permission to take the lock) it
  runs anyway, unprotected: then switch off automatic suspend yourself.
- **Battery: keep it plugged in.** At critical battery the desktop's emergency suspend or hibernate can override the lock.
- **Updates: switch off automatic restarts** for the night.
- **Terminal and logout.** Closing the terminal is safe (the script ignores SIGHUP), logging out of the desktop is not; to survive
  that too, start it with `setsid nohup ./run_unattended.sh > /dev/null 2>&1 &`.
- **Load and disk.** Leave the machine otherwise idle (the game renders in software and the bug is a race, see
  [Time and machine load](#time-and-machine-load)). Screenshots and logs take some space in `OUT`; Docker images are built in the smoke
  stage the first time (1-2 GB each).

**How long.** About 34 cells per build with the defaults (6 X11 environments x 3 screens + 8 Wayland x 2), 5 runs each, so roughly
68 cells for two builds. At the usual 1-2 min per run with `--toggle`, that is about 6-12 hours. Lower `RUNS`, or narrow the environments or screens, for a shorter run.

## In CI (GitHub Actions)

`.github/workflows/ui-tests.yaml` (#108) runs the tests on GitHub's runners, started by hand: **Actions > UI tests > Run
workflow**, or `gh workflow run`. It runs on the branch you start it on (`--ref`).

| Input | What it takes | Default |
|---|---|---|
| `builds` | builds to test, space separated, `LABEL=SOURCE`. SOURCE: `run:latest` (the newest AppImage built on the branch), `run:ID` (a build-all run), `release:latest` (the newest OoliteProject/oolite release, pre-releases included), `release:TAG`, `url:https://...`. The label names the build in the report; the plan lists which run, commit or release each source picked | `latest-ci=run:latest`: the newest AppImage CI built on the branch the run starts from |
| `desktops` | `all`, a session (`x11`, `xwayland`, `wayland` = native Wayland), an OS (`arch`, `debian`, `fedora`, `ubuntu`), a `[sets]` name from `environments.toml`, or environment names; comma separated, `+` for the desktops in both (`ubuntu+wayland`) | `standard`: 7 desktops that cover where the window bugs have been (see `[sets]` in `environments.toml`; `all` adds the rest) |
| `runs` | runs per desktop: 3 for a verdict, 1 for a quick look | `3` |
| `control` | with several builds, the label the others are compared against | the first build |
| `tests` | only these tests (`has_frame,f12_toggle`) | every test |
| `screen` | screen size | `1920x1080` |

```
# the defaults: the branch's newest CI build on the standard desktops
gh workflow run ui-tests.yaml --ref my-branch
# the branch's own build, every desktop
gh workflow run ui-tests.yaml --ref my-branch -f builds="mine=run:latest" -f desktops=all
# the latest release, native Wayland only
gh workflow run ui-tests.yaml -f builds="rel=release:latest" -f desktops=wayland
# the branch against the latest release: a verdict per desktop (FIXED, REGRESSED ...)
gh workflow run ui-tests.yaml --ref my-branch -f builds="rel=release:latest mine=run:latest" -f control=rel
```

The `plan` job checks both selections first (`uitest ci-plan`, `uitest fetch --check`), so a misspelt desktop or a missing
build fails in seconds, naming what exists. Then one job per Docker image runs its desktops, and `summary` merges every job's
results (`uitest merge`) into one desktop matrix, in the run's summary page and in the `ui-results-summary` artifact.

Not on a GitHub runner: the live desktop and headed KWin. `all` leaves them out and the plan says so; naming one fails.

**The GNOME desktops** (`gnome-wayland-native`, `gnome-wayland-native-noplugins`, `gnome-wayland-x11`, `mutter-native`: the
`stages` environments) have a pipeline of their own, `.github/workflows/ui-tests-gnome.yaml` (#140): **Actions > UI tests (GNOME)
> Run workflow**. Each GNOME image is about 5 GB and takes 10-20 minutes to build, and GNOME takes about 6 minutes a run, so it runs
one job per desktop. Its inputs are the same as above; `desktops` defaults to `all`, every GNOME desktop, and takes the same
selections (`ubuntu+wayland`, `arch`, names). The main pipeline leaves the GNOME desktops out, naming the GNOME one.

```
# the branch's newest CI build on every GNOME desktop
gh workflow run ui-tests-gnome.yaml --ref my-branch
# the latest release against the branch, native GNOME Wayland on Ubuntu only
gh workflow run ui-tests-gnome.yaml --ref my-branch -f builds="rel=release:latest mine=run:latest" -f desktops=ubuntu+wayland -f control=rel
```

`./uitest.py ci-plan --gnome all` shows its jobs.

The same commands run locally: `./uitest.py ci-plan arch+xwayland` shows the jobs a selection makes, `./uitest.py fetch
rel=release:latest --out work/scratch/builds` downloads a build, and `./uitest.py merge results/all results/a results/b` joins one
build's result sets.

## Output files (`results/<name>.*`)

| File | Contents |
|---|---|
| `<name>.md` | the report, summary first (#112): a title naming the build(s) and the number of desktops, when it ran, Purpose, then **Summary** (per build, how many desktops pass every check, and a table of each failed check: ❌ known bug (from `known_issues.toml`, with its issue), ❌ failed, ⚠️ flaky, with where and runs passed; then regressions: "none can be stated" for one build, or per candidate a verdict table, 🔴 REGRESSED always shown, with where and which checks changed), **What failed** (the matrix cut down to the desktops and checks with a failure, then one line naming the desktops that passed every check), **Desktop matrix** (one row per desktop, OS / window manager / session, one column per matrix column the run has results for, from the tests' `ui` markers: `3/3 ✅` every run passed, `2/3 ❌` at least one failed, ➖ not applicable, ❓ not measurable, with numbered notes from `known_issues.toml`; a failing column with several tests gets a note naming the test that failed), coverage per candidate, **Evidence** (the builds and where each AppImage came from, when each ran, the command line that repeats the run, the `--report-only` line that renders the report again, and the files next to it), then, folded, **What a pass covers** (the tests and windows measured, where, and what no test covers: a PASS means only that), **Verdict detail**, **Window decorations loaded** (per environment: the libdecor plugin the game mapped, bundled or from the host, and whether a host GTK library came in, read from `/proc/<pid>/maps` once the window is up, #98; RESULT `decor_plugin=` `host_gtk=`), folded **What ran where** (environment x test grid: runs passed / measured, `3/3 (PASS)`, `–` = not run, then each skip reason and where it applied), **What cannot be tested where** (each test an environment cannot measure, with the reason, built from the run's skips so fixed limits drop off), and with two builds the verdicts per cell; live-desktop table |
| `<name>.raw` | one RESULT line per run (with `start`, a UTC timestamp, and `startup_secs`), one TEST line per test (its `screen` size, `column` and `window` from its ui marker and its checks, outcome, `start`, `secs` over setup + call + teardown, reason), plus WMVER / HOSTENV / SKIP lines |
| `<name>-env.txt` | the machine and tool versions |
| `<name>.parts/` | raw output and JUnit XML per container |
| `<name>.logs/` | the game's `Latest.log` for every launch (key presses are logged) |
| `<name>.logs/pointer-<env>.log` | GNOME stages cells only: one line per click following its pointer hop by hop (#128): where the X server has it and the window under it; the raw pointer motion the X server got; the motion it sent the game's window (X Input 2 when the game has loaded SDL3, core always); and the motion SDL in the game got (`SDL_EVENT_LOGGING=2`). GNOME Shell's side is in `stage-shellinput` |
| `<name>.shots/` | screenshots |

The console prints the desktop matrix in plain text (`3/3 (PASS)`, `0/3 (FAIL)`, `N/A`, `N/M`), then ends with `Result: N passed, M failed`
(one build) or the number of REGRESSED cells (comparison), then `PASS` or `FAIL`. Every pass count, in the console, the report and the
stages summary, is written one way: runs passed / runs, then the verdict, `3/3 (PASS)` or `0/3 (FAIL)` (#102).
A skipped test always says which of three kinds of skip it is. None of them is a failure, and they mean different things:

| Verdict | Meaning | Example |
|---|---|---|
| NOT APPLICABLE | The behaviour is not a feature of the game in this environment, so there is nothing to test | Centring on weston-native: on native Wayland the game cannot position its window, and weston places new windows at random |
| NOT MEASURABLE | The behaviour applies, but this environment gives us no way to observe it yet. This is a coverage gap: it has an issue | Key focus on headless weston before #53 gave it a seat with a keyboard |
| NOT TESTED | This run chose not to run the test | F12 without `--toggle` |

**Exit codes (stable):**
- `0` PASS: one build: every test passed; comparison: nothing REGRESSED (SUSPECT, STILL BROKEN and NEEDS MORE RUNS show in the report but do not fail).
  A comparison with a SUSPECT cell (the candidate failed where the control passed, in too few runs to be sure) ends **NOT PROVEN**
  instead of PASS, still with exit 0: rerun it with more runs, or use `--strict`.
- `1` FAIL: one build: a test failed; comparison: something REGRESSED, or with `--strict` is SUSPECT or STILL BROKEN.
- `2` could not run: bad arguments or AppImage path, Docker unusable while Docker environments were requested (the report is still
  written, with "not available" rows), or nothing was measured.

## The desktop matrix

Every report has a **desktop matrix**: one table that answers "does each check work on each desktop?". It is built from the run's
TEST lines, so it is the same for one environment or for all of them. In a comparison each build gets its own matrix, headed with
its label and role (control, or candidate 1 of 2), and shows only the desktops that build ran.

**Every column gets a verdict in a comparison.** The columns the RESULT lines measure (title bar, focus, centring, renders, F12) are
judged from them; every other column (keys, click, saved size, F12 big, launch, preconditions) is judged from its TEST lines, run by
run, the same way. A run's TEST lines also count towards "Runs with every measured criterion passing", so a run of TEST-only checks
(`--tests title_menu_item_can_be_clicked`) is measured, and a failed test fails its run (#124).

**Rows: one per desktop.** A desktop is an OS, a window manager and a session: `Arch | KWin 6.8.4 | Wayland`. The OS is the
distribution the test image is built from (`os` in `environments.toml`). The session is how the game talks to the display:
- X11: an X server and a window manager.
- XWayland: a Wayland compositor, with the game forced onto X11.
- Wayland: the game as a native Wayland client.

**Columns: one per check, in the order the game shows them.** The header's first row names the group, and the row under it names
the check:

| group | checks |
|---|---|
| start | prereqs (the test tools work here), launch, renders |
| splash | no title bar, centred |
| game window | title bar, centred, focus, size, keys, click, F12, F12 big |
| other | tests that name no column; shown only when there is one |

A test puts itself in a column with its `ui` marker (`@smoke(Column.F12)`, see [Add a test](#add-a-test)). Columns are added by
`Column` members in [`markers.py`](src/oolite_ui_test_framework/markers.py), so they come from the data, not from a fixed list. A
column with several tests (prereqs has eight) counts a run as passed only when all its tests passed in that run. A table under the
matrix says what each column checks.

**Cells:**

| Key | |
|---|---|
| `3/3 ✅` every run passed | `2/3 ❌` at least one run failed (runs passed / runs measured) |
| ➖ not applicable: not a feature there | ❓ not measurable: a gap in the test tools, with an issue |
| `not run`: the environment or the test did not run | ¹ ² …: a numbered note under the table |

**Notes** come from three places:
- **A known issue** in [`known_issues.toml`](known_issues.toml): the environments, the column, the issue link and what goes wrong. It
  shows only on a cell that does not pass, so a fixed issue disappears from the matrix by itself; then remove its entry.
- **A skip's own reason**, for not applicable and not measurable cells.
- **For a failing column with several tests**, which test failed and in how many runs.

A failure with no note is news: nobody has explained it yet.

**Where it appears:**

| Where | What the cells say | Columns |
|---|---|---|
| each run's report, `results/<name>.md` | results: `3/3 ✅`, `0/3 ❌` | the columns that have results; `--all-columns` adds the rest as `not run`, to see the gaps |
| the terminal, at the end of a run | the same results in plain text: `3/3 (PASS)`, `0/3 (FAIL)`, `N/A`, `N/M` | as the report |
| [`docs/coverage.md`](docs/coverage.md), the coverage map | what we run, not results: ✅ we run this check here, ❌ we do not yet | every column, so gaps show |

Regenerate the coverage map from the raw files of the latest full run with `./uitest.py coverage results/<run>.raw [results/<later
run>.raw ...]`; a later file wins for the environments it has. [`examples/example-report.md`](examples/example-report.md) is a
real one-build report, summary first.

## Environments

`environments.toml` lists them; its header comment documents every key. Kinds:

- **x11**: an X server (Xvfb, or Xorg with two dummy monitors for `2head`) plus the window manager.
- **wayland**: a compositor; with session `XWayland` the game uses its Xwayland, with `Wayland native` it uses SDL's Wayland driver.
  `headed = true` runs it as a window on your desktop.
- **host**: your own desktop; nothing is started.
- **stages** (#80): the desktop comes from the [stage scripts](stages/README.md). `cell = [distro, desktop, session]` names the
  folders in `stages/`, and `game = "native"` or `"x11"` says how the game picks its video driver. The container is built from
  `stages/distros/<distro>/Dockerfile`; `stage.sh start` starts the desktop and `stage.sh tidyup --all` stops it. The game is
  started by the framework, as in every other environment. RESULT lines add `distro= desktop= session= game=`. So far:
  `gnome-wayland-native` and `gnome-wayland-x11` (Ubuntu 26.04, GNOME 50), and `gnome-wayland-native-noplugins`, the same desktop
  without libdecor's decoration plugins (`variant = "noplugins"`, #98), only when named with `--env`.

How each environment is observed is set by `probes`: `x11` (python-xlib, or xwininfo/xprop/xdotool), `kwin` (KWin scripting over
D-Bus), `sway` (IPC), `gnome` (the stages' `observe.sh`, i.e. GNOME Shell's own view; it also takes the window screenshots), `ask`
(yes/no questions), `none`. How keys are sent is set by `keys`: X11 key events (default), or `fakeinput`
(KWin's fake-input protocol, needed under KWin on Wayland, where X11 key events never reach the game). `devices` lists host devices
passed into the container: the headless KWin environments need `/dev/udmabuf`, a render device without a GPU (KWin refuses to run
without one, [KDE 527906](https://bugs.kde.org/show_bug.cgi?id=527906)); if the host lacks it, the `render_device` precondition test
fails and says how to load it. Native KWin screenshots go through KWin's ScreenShot2 D-Bus interface, cropped to the game window.

### Adding an environment or screen size

How much work it is depends on what you add. Each guide has a worked example.

| To add | Work | Guide |
|---|---|---|
| a screen size | none: a command-line option | [docs/adding/screen-size.md](docs/adding/screen-size.md) |
| an X11 window manager | one package, two tables in `environments.toml` (its family and its environment) | [docs/adding/x11-window-manager.md](docs/adding/x11-window-manager.md) |
| a Linux distribution | one Dockerfile, two tables | [docs/adding/distro.md](docs/adding/distro.md) |
| a Wayland compositor | configuration for XWayland; for native Wayland, usually one probe module (code), and a key injector folder if it needs its own | [docs/adding/wayland-compositor.md](docs/adding/wayland-compositor.md) |
| Windows or macOS | a new back end for the desktop, probe, input and screenshots | [docs/adding/other-os.md](docs/adding/other-os.md) (what it would take) |

The guides share one list of terms: [docs/adding/terms.md](docs/adding/terms.md).

## Add a test

Add a function to a file in [`tests/ui/`](../../tests/ui/) (`app/`, `window/` or `screen/`), plus, if it needs a new rule, a small check
function in `src/oolite_ui_test_framework/pass_fail.py`. It runs for every environment x run of the one build under test, with ids like
`test_gets_focus[marco-x11-run3]`. Select with `-k` or the markers `-m family_kwin`, `-m session_xwayland`, `-m env_marco`;
`@pytest.mark.only_wm("marco")` limits a test to some environments.

**Its column in the desktop matrix, and its window (#109).** Mark the test with the column it belongs to; run it and the column appears
in the report's matrix (columns are in `markers.Column` order; a test with no column goes in "other", a column that appears only when such a test ran;
see [The desktop matrix](#the-desktop-matrix)):

    from oolite_ui_test_framework.markers import Column, Window, smoke, ui_test

    @smoke(Column.F12)                                         # in the smoke test; window defaults to the game window
    def test_f12_toggle(fresh_game, env_session): ...

    @smoke(Column.SPLASH_CENTRED, window=Window.SPLASH)        # measures the splash
    def test_splash_centred(launched_game, env_session): ...

    @ui_test(Column.KEYS, window=[Window.SPLASH, Window.MAIN])  # not in the smoke test; measures both windows

- `smoke(...)` is `ui_test(..., smoke=True)`; `-m smoke` selects the smoke tests. `window=[]` means the test measures no window (a
  precondition). A new column is one member of `Column` in `markers.py`, with its group, label and description.
- The same decorator on a class, as a module's `pytestmark`, or as `ui_defaults = smoke(...)` in a folder's `conftest.py` sets the
  defaults for every test under it (pytest itself ignores a `pytestmark` in a conftest.py). **The closest setting wins, argument by
  argument:** function, class, module, the nearest folder, then its parent folders. So a folder can set only `window`, and a module in
  it only the column. `./uitest.py tests` lists every test with its column, windows and smoke flag, and where each was set.
- A value that is not a `Column` / `Window` member (a plain string, a typo) stops collection with the valid names and where it was set.
- **The window cannot drift from what the test measures.** Every check in `pass_fail.py` declares the window it reads
  (`@measures(Window.SPLASH)`); for an ad hoc check, say it: `enforce(result, window=Window.SPLASH)`. A test whose check measured a
  window the test does not declare fails with `UI MARKER: ... set window=Window.SPLASH`; a test that declares several windows must
  tag each untagged check. The TEST line records the windows measured (or the declared ones when the test has no tagged check).
- Select by column or window with `--columns` / `--windows` (`--ui-column` / `--ui-window` for pytest); pytest's `-m` cannot select on
  a marker's arguments.
- A known issue in `known_issues.toml` names its column by its `Column` name (`check = "F12_LARGER_THAN_SCREEN"`, or a list).

**Launch rules: fixtures are opt-in.**
- `launched_game`: share one launch. Read-only checks (frame, focus, centred) use it; the game starts once per (environment, build,
  run) and every such test inspects that record.
- `fresh_game`: a launch of your own, for tests that change game state (the F12 toggle: `fresh_game.toggle()`).
- `app`: a launch of your own as a scenario handle (wait for a screen, look at it, press keys); see `app.py` and `ui/pages/`.
- `env_session` or `case` alone: no game, for tests such as "the environment started" or "the AppImage is readable". Mark them
  `@pytest.mark.once_per_build` to run once.
- `@pytest.mark.needs_toggle`, `needs_window_probe`, `needs_keys` and `needs_mouse` skip with a reason when the run or environment cannot support the test.

**Waiting, and the game's log.**
- Wait on the *result*, not a fixed time: poll what the player would see (the screenshot) or what the window manager reports (frame,
  focus, full-screen state) until it changes, with a limit. `App.wait_until`, `press_until` / `click_until` and the F12 round trip
  all work this way.
- The game's own log (`game_log.py`) is evidence that an input *arrived*, and of what the game *asked for* (window size, GL errors).
  Use it to explain a failure ("the game logged 0 key presses") and to decide what the harness does next (the fallback F12 is sent
  only if the game never logged the first one: a second F12 after one that worked switches straight back).
- Never use the log as the verdict on what the player sees. In #773 the game logged nothing wrong while its window had no title bar
  and no focus. A logged key is not proof it acted either: under sway the game logged every Down while the highlight never moved,
  because down and up arrived in the same frame.
- The game writes its log about every 2 s, so a log line can lag the event by that much; polling the screen is faster.

pytest decides: each test passes or fails; `pytest.skip(reason)` means NOT TESTED / NOT MEASURABLE, and the reason appears in the report.
The plugin writes the raw file (RESULT, TEST, WMVER, HARD lines) and a pass-rate summary; `report.py` makes the report from it.

**Sharing the running game.**
- pytest reorders the tests so all tests of one (environment, build, run) share one launch; then the game is stopped and the next starts.
- A test that uses `launched_game` must leave the game as it found it. To change state and put it back, use a restoring construct, never
  code at the end of the test body:

      def test_survives_resize(launched_game):
          with launched_game.temporarily(lambda: resize(launched_game, 800, 600), lambda: resize(launched_game, 1280, 720)):
              assert still_runs()          # the restore runs even if this assert fails

- After every such test a quick check compares the game with its baseline (alive, same geometry and fullscreen state, same focus). If it
  differs, the game is relaunched and the report warns "state not restored by test_x".
- When in doubt, use `fresh_game`.
- Tests run one at a time on purpose: one display and one window manager per container, and focus and timing are global. pytest-xdist
  with more than one worker is refused.

### New scripts must be committed executable

A file that starts with `#!` is run directly, so git must record it as `100755`. On a checkout with `core.fileMode=false` (any NTFS
checkout) `chmod +x` does not reach git: use `git update-index --chmod=+x FILE` before committing. CI checks git's recorded modes
(`python3 -m oolite_ui_test_framework.git_modes`, #100) and `tests/test_script_modes.py` checks the disk.

## How it works

- `uitest` calls `hostrun.py`, which builds the images and starts one container per (environment, screen size). The framework is
  mounted at `/uitest` and the game tests at `/gametests`.
- Inside, pytest runs the game tests with the plugin (`plugin.py`). `session.py` starts the display server and window manager and
  waits until it is ready (`_NET_SUPPORTING_WM_CHECK`, or the Wayland socket).
- `scenarios.py` launches the game, samples the window every 0.5 s, takes a sample 2 s after the first size change, and stops once
  the window has not changed for 3 s after that (`--ui-settle`, 0 = always 14 s) or at 14 s; then it runs the F12 round trip. It only records; `geometry.py` and `pass_fail.py` judge.
- `report.py` turns the raw file into the report (one-sided Fisher test between control and candidate).
- The raw results keep the `wm=` field name (the environment) so that older results stay readable.

## Host mode

`--host` runs the game **on your desktop** (your libraries and drivers) with **the same pytest tests** as the Docker environments:
startup checks, title menu, keys, mouse clicks and, with `--toggle`, the F12 round trip.

- **pytest comes from a venv of its own**, `tools/oolite-ui-test-framework/.venv-host/` (not in git), made on first use with
  `python3 -m venv` and pytest 9.0.2 from PyPI (needs the network once; log in `results/host-venv.log`). Nothing is installed into the
  host's own python. If the venv cannot be made, only the startup checks run and the report warns which tests did not.
- **X11 and XWayland:** the game runs on the host; window state, screenshots, keys and clicks go through one long-lived
  `xtool serve` in a helper container that shares your X display (`xtool.py`), so python-xlib and xdotool need not be on the host. Key
  repeat is switched off for the run (a held key must be one press, as in the containers) and switched back on afterwards.
- **Native Wayland:** measured through KWin D-Bus or sway IPC where available; otherwise you are asked up to three yes/no questions
  (`--no-prompt`: recorded as not tested). There are no screenshots there, so the screen tests are NOT MEASURABLE, as in the headless
  native environments.

On KDE under XWayland, frame and focus are cross-checked with KWin. About 20 s per startup run, plus about 20 s for each screen test;
the pointer moves and keys are pressed on your desktop, so do not touch the mouse or keyboard.

## Time and machine load

About 30-70 s per run, depending on the tests (startup sampling alone takes 14 s). Runs = environments x screen sizes x builds x
`--runs`, so a default comparison (6 window managers x 2 builds x 10 runs) takes several hours per screen size. The game renders in
software and the bug is a race, so do not load the machine while a long run is going.

## Licence

GPL-2.0-or-later, like Oolite. The framework only runs the AppImage as a separate program.
