# Is this bug ours or a library's?

A check that fails on one desktop can be the game's fault, or the fault of a library the AppImage bundles, such as libdecor-rs, which
draws the window's title bar on native Wayland desktops. This guide shows how to tell them apart with the tests, and how to check that
a library's fix works before telling its authors. It uses the scripts in `investigate/`. The worked example at the end is the
libdecor-rs 0.1.3 check of 2026-12-09 (#123), where two of three "library bugs" turned out not to be the library's.

New to a term here? See [Terms used in these guides](adding/terms.md).

## The method: change one thing at a time

Each comparison changes exactly one thing, so a difference in the results can only come from that thing.

| Build | What it is | Answers |
|---|---|---|
| **baseline** | the release that shows the bug, unchanged | is the bug there, today, on this machine? |
| **candidate** | the build that should fix it, e.g. a CI build with the new library | is it fixed, and did anything else change? |
| **control** | the baseline with only the library swapped (`swap-lib.sh`) | is it the library, or the rest of the candidate? |

A candidate usually differs from the baseline in more than the library: it is a newer build of the game too. If the candidate fixes one
check and breaks another, the control says which change did it: when the control behaves like the candidate, it is the library.

Run the baseline on the same day as the others, and when a result is surprising, run the baseline and the build that surprised you
**one after the other, several times, alternating**. A desktop can fail for reasons of its own that come and go between sessions, and
then a baseline from yesterday and a candidate from today differ for no reason in either build (the worked example has one). The
stages images (GNOME) also come from rolling distributions, so an image rebuilt in between can change a result by itself. `uitest
run` records each environment's version in the report (the "Window manager" column), so a changed version is visible.

Use 3 runs or more per build. One run shows that something works, not that it works every time.

## Step 1: get the builds

**A CI build** (the candidate), from the run's URL, `.../actions/runs/<RUN_ID>`:

    investigate/fetch-ci-appimage.sh OoliteProject/oolite RUN_ID

It puts the AppImage in a folder of its own under `work/scratch/` and prints what the build bundles:
- the libraries whose file names give a version (`lib/libSDL3.so.0.4.22`);
- the libdecor package lines from the run's AppImage build logs. The AppImages bundle libdecor-rs, whose library has no version
  string, so the build log is the record of which version went in;
- the SHA-256 of the bundled `libdecor-0.so.0`'s code (see below).

> **Watch out: `gh run download` may refuse the artifact** with "would result in path traversal" although the zip holds one plain
> file. `fetch-ci-appimage.sh` downloads the zip through the API instead, and refuses a zip that holds anything but one AppImage.

**Which library is it?** Compare the code of two copies with `investigate/text-sha.sh LIBRARY`. The AppImage build rewrites a bundled
library's headers, so the files differ, but the same build of the library has the same code (`.text` section). To check that an
AppImage bundles a package's library, unpack the package and compare:

    investigate/text-sha.sh pkg/usr/lib/libdecor-0.so.0        # the package
    3bb7a9c8277433a9
    # fetch-ci-appimage.sh printed: lib/libdecor-0.so.0 .text sha256 3bb7a9c8277433a9

**The control:** the baseline release with only the library replaced:

    investigate/swap-lib.sh Oolite-1.93.1-264-deployment-x86_64.AppImage \
        lib/libdecor-0.so.0=/path/to/new/libdecor-0.so.0 --label libdecor-rs-0.1.3

`PATH_IN_APPIMAGE=REPLACEMENT` names both the file inside the AppImage and what replaces it; give several pairs to swap several
files. The label names the change, and the result is `Oolite-1.93.1-264-deployment-x86_64+libdecor-rs-0.1.3.AppImage`, alone in its own
folder under `work/scratch/`. The script reads every swapped file back from the new AppImage and stops if one differs. It never runs
the AppImage.

> **Watch out: keep each AppImage alone in its folder.** `uitest run` copies everything next to an AppImage into the game's folder
> (game data may sit there), and stops with a message if it finds files other users cannot read, such as an extracted
> `squashfs-root/`. The scripts make a folder for each AppImage for this reason.

## Step 2: run the same desktops on each build

    ./uitest.py run rel264:/path/baseline.AppImage --env mutter-native,weston-native --runs 3 --toggle --name baseline-... --desc "..."
    ./uitest.py run up266:/path/candidate.AppImage --env mutter-native,weston-native --runs 3 --toggle --name candidate-... --desc "..."

`--env` takes one comma-separated list: given twice, only the last counts. Start with the desktops where the bug shows, then run the
full grid on the candidate before calling it a fix.

Each run takes the CPU for minutes (a GNOME desktop: about 6 minutes a run). On a shared machine, run one at a time.

## Step 3: compare

    ./uitest.py compare --control results/baseline-....raw --candidate results/candidate-....raw --candidate results/control-....raw

Read the verdicts per cell. Every column of the desktop matrix gets one (#124). **FIXED** and **REGRESSED** need enough runs to be
significant, so 3 runs against 3 usually give **NEEDS MORE RUNS** or **SUSPECT**. That is the statistics being honest, not a fault:
a clean change across 3 runs is worth reporting, with the run counts. A comparison with a SUSPECT cell (the candidate failed where
the baseline passed) ends **NOT PROVEN** instead of PASS: rerun those desktops with more runs, alternating as above, before calling it
a regression.

## Step 4: when a check looks wrong, look inside the desktop

A probe reads the desktop's own view of the window. When a result contradicts the screenshots, or what the library's authors see,
check what the probe read before reporting it: the probe may be wrong.

**weston:** `investigate/weston-scene.sh` starts weston-native exactly as `environments.toml` does, launches the game, and saves
weston's scene graph (what the weston probe reads) and a screenshot every half second:

    investigate/weston-scene.sh up266 /path/Oolite-1.93.1-266-deployment-x86_64.AppImage

The output goes in `results/weston-scene/up266/`: `sg-NN.txt` and `shot-NN.png` for each sample, the weston and game logs, and
`summary.txt`, which says for each sample the game's windows, the subsurfaces under each (what libdecor draws: title bar, borders),
whether weston has each one mapped and drawn, and what the probe made of the sample:

    sg-05  (screenshot shot-05.png)
      window 33 'Oolite v1.93.1-266 by OoliteProject - 20' at 768x768+487+78, buffer 768x768
        subsurface 51 at 0x0+0+0, unmapped, no buffer
        ...
      probe: framed=0 outer=768x768+487+78 client=768x768+487+78 window=33

That is the splash with its frame hidden. Compare the probe line with the screenshot of the same sample. It needs the
`oolite-uitest-wayland` image, which any `uitest run --env weston-native` builds, and takes a CPU for about 20 s plus the sampling time.

**GNOME:** GNOME Shell's own JavaScript can be run in the stage with `shell_js` (`stages/desktops/gnome/wayland/gnome.sh`), e.g. to
ask which actor is under the pointer. There is no script for it yet; #128 in the worked example shows what it found.

## Worked example: libdecor-rs 0.1.3 (2026-12-09)

**The question.** libdecor-rs 0.1.3 was meant to fix two bugs of the bundled 0.1.2 on native Wayland desktops: the splash had a title
bar, and F12 did not return to a window (OoliteProject/oolite#793). Upstream CI run 48142991063 built 1.93.1-266 with it.

**The builds.**

| Role | Build | How |
|---|---|---|
| baseline | 1.93.1-264 release (libdecor-rs 0.1.2) | run 4 of #98, the day before |
| candidate | 1.93.1-266 from CI (libdecor-rs 0.1.3) | `fetch-ci-appimage.sh OoliteProject/oolite 48142991063`: it printed `libdecor-rs 0.1.3-1` from both AppImage build logs, and `lib/libdecor-0.so.0 .text sha256 3bb7a9c8277433a9` |
| control | 264 with only `lib/libdecor-0.so.0` taken from 266 | `swap-lib.sh` (the libdecor first unpacked from 266 with `unsquashfs`), label `libdecor-rs-0.1.3` |

**What the runs showed, and what was true.**

1. **Fixed by 0.1.3:** on GNOME and mutter Wayland the splash had no title bar and F12 came back to a window, 3/3 each, where the
   baseline failed 0/3. The control did the same on mutter, so it is the library.
2. **weston-native, splash title bar 0/3 with 266, though every screenshot showed none.** `weston-scene.sh` showed why: libdecor-rs
   0.1.3 hides a frame by unmapping its subsurfaces, and the probe still counted them as a title bar. A probe bug, fixed in #126.
3. **mutter-native, click 0/3 with 266 and with the control, against 3/3 in the baseline.** That looked like a 0.1.3 regression, and
   the control seemed to prove it. But the baseline was from the day before. Run alternately on the same evening, the unchanged 264
   failed too (264 worked in 3 sessions of 4, 266 in 1 of 4). The cause was GNOME's: the stage hid the overview during GNOME 51's
   startup animation, which left an invisible input cover over the screen for the whole session, so the pointer never reached the
   game, whatever the build (#128, fixed in #130). Since then the same click passes 3/3 with 266.

**The lessons:** a same-day, alternating baseline before blaming a build; and a look inside the desktop before trusting a probe.
