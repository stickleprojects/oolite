# Run 5: Oolite 1.93.1-264 against 1.93.1-266

For [OoliteProject/oolite#793](https://github.com/OoliteProject/oolite/issues/793): does 1.93.1-266 (libdecor-rs 0.1.3) fix the splash
title bar and the F12 round trip on native Wayland, without breaking anything that worked in 1.93.1-264 (libdecor-rs 0.1.2)?

Both builds are the deployment AppImages as published. The tests ran in Docker with software rendering, at 1920x1080, every test
with F12. A pass covers only the tests and desktops listed in each report: these are containers, not real desktops or GPUs.

## Reports

| Report | Desktops | Runs | Date | Result |
|---|---|---|---|---|
| [All desktops, 3 runs](report-19-desktops-3-runs.md) | all 19 | 3 each | 9-10 Dec 2026 | 264 fails the splash title-bar check on the 4 native Wayland desktops; 266 has no failed checks |
| [Native Wayland, 10 runs](report-3-desktops-10-runs.md) | GNOME 50.1, Mutter 51.2, Weston 15.0.1 (native Wayland) | 10 each | 10-11 Dec 2026 | 266 passes the splash and both F12 checks 10 of 10 on all three; 264 fails them |

**Reading the headlines.** A report gives each desktop its worst outcome and needs enough runs before it calls anything:

- The 3-run report says **NEEDS MORE RUNS** because 3 runs are too few for a verdict. That is why the 10-run report followed, on the
  three desktops where 264 fails. Its one **SUSPECT** cell, a click on GNOME XWayland that failed in 1 of 3 runs, was a fault in the test
  itself, fixed since (stickleprojects/oolite#128).
- The 10-run report says Weston is **STILL BROKEN** because one other check (the title screen is drawn) failed in 1 of 10 runs with
  both builds, so 266 did not cause it. Weston's splash and F12 checks are fixed, as its desktop matrix shows.

## How to run it yourself

You need Linux with **Docker** and **python3 3.11 or newer**. The window managers, pytest and the measuring tools live in Docker
images, which the first run builds (1-2 GB each, a few minutes each).

1. Get the test framework at the commit each run used:

   ```sh
   git clone https://github.com/stickleprojects/oolite.git
   cd oolite
   git checkout c5c4f622b   # the all-desktops run; use 3bd5a1dff for the 10-run one
   cd tools/oolite-ui-test-framework
   ```

2. Download the two AppImages from the Oolite releases, check them and make them executable:

   ```sh
   mkdir -p apps
   curl -L -o apps/Oolite-1.93.1-264-deployment-x86_64.AppImage \
     https://github.com/OoliteProject/oolite/releases/download/1.93.1-264/Oolite-1.93.1-264-deployment-x86_64.AppImage
   curl -L -o apps/Oolite-1.93.1-266-deployment-x86_64.AppImage \
     https://github.com/OoliteProject/oolite/releases/download/1.93.1-266/Oolite-1.93.1-266-deployment-x86_64.AppImage
   sha256sum apps/*.AppImage
   chmod +x apps/*.AppImage
   ```

   The checksums should be:

   ```
   c423f330c2e148d2012fc8145bba413f42becce3fd3949ce2c4afba9eed66e01  apps/Oolite-1.93.1-264-deployment-x86_64.AppImage
   892e63a06d31478be6bf1a6fc7548d8c8cd3b92c500820601423699ffe97b2ae  apps/Oolite-1.93.1-266-deployment-x86_64.AppImage
   ```

3. Run the comparison. 264 is the control, so the report shows what 266 changes.

   All 19 desktops, 3 runs each (about 4.5 hours on our 8-thread laptop):

   ```sh
   ./uitest.py rel264:apps/Oolite-1.93.1-264-deployment-x86_64.AppImage \
               up266:apps/Oolite-1.93.1-266-deployment-x86_64.AppImage \
     --control rel264 \
     --env marco,xfwm4,openbox,openbox-fedora,openbox-ubuntu,muffin,kwin,mutter,kwin-xwayland,kwin-native,sway-xwayland,sway-native,mutter-xwayland,mutter-native,weston-xwayland,weston-native,gnome-wayland-native,gnome-wayland-native-noplugins,gnome-wayland-x11 \
     --screens 1920x1080 --runs 3 --toggle \
     --name rel264-vs-up266 --desc "264 against 266 on every desktop, 3 runs"
   ```

   The three native Wayland desktops, 10 runs each (about 5 hours on the same laptop):

   ```sh
   ./uitest.py rel264:apps/Oolite-1.93.1-264-deployment-x86_64.AppImage \
               up266:apps/Oolite-1.93.1-266-deployment-x86_64.AppImage \
     --control rel264 \
     --env gnome-wayland-native,mutter-native,weston-native \
     --screens 1920x1080 --runs 10 --toggle \
     --name rel264-vs-up266-10runs --desc "264 against 266 on native Wayland, 10 runs"
   ```

4. Read the report: `results/<name>.md`, the same layout as the reports above. The game logs and screenshots of every run are next to
   it, in `results/<name>-<label>.logs/` and `results/<name>-<label>.shots/`.

Every option, the output files and how to add a desktop: [the framework reference](https://github.com/stickleprojects/oolite/blob/stickleprojects/tools/oolite-ui-test-framework/README.md).
