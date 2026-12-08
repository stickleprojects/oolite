# How to add an X11 window manager

This guide adds an X11 window manager, such as IceWM, to the tests. It takes one package name and one table in
`environments.toml`, roughly half an hour including the first run. No code changes: the X11 tools that watch the window and send
keys work the same under any X11 window manager.

New to a term here? See [Terms used in these guides](terms.md).

## Before you start

- The window manager must be packaged for the image's distribution. The X11 images are `arch` (Arch), `debian` (Debian 12), `fedora`
  (Fedora 44) and `ubuntu` (Ubuntu 26.04); `[images.*]` in `environments.toml` names each one's Dockerfile.
- If it is not packaged for any of them, add an image first: see [How to add a distribution](distro.md).

## Steps

1. **Install it in the image.** Add the package to the image's Dockerfile. On `arch`, that is the list in the `for p in ...` line of
   `docker/Dockerfile.arch`. The image rebuilds by itself on the next run: uitest labels each image with a hash of its Dockerfile
   and of every file in `docker/`, and rebuilds an image whose hash has changed.

   > **Watch out: a misspelt package does not stop the build.** The Arch image installs window managers one by one and carries on
   > past a failure, printing `MISSING <package>`. The image is then built without the window manager. Look for that line in
   > the image's build log in the results folder.
2. **Describe it.** Add a table to `environments.toml`, next to the other X11 window managers:

        [env.<name>]
        family = "<name>"            # groups environments of one window manager (e.g. the three openbox ones)
        session = "X11"
        image = "arch"
        kind = "x11"                 # uitest starts an X server, then the start commands
        start = ["<command>"]        # starts the window manager and keeps running
        version_cmd = "<command> --version"
        version_re = "[0-9][0-9.]+"  # the version shown in the report
        probes = ["x11"]

   The header comment of `environments.toml` documents every other key. Most window managers need none of them.
3. **Check the file.** `./uitest.py --list` shows the new environment, or says which key is wrong.
4. **Run it.** `./uitest.py run <label>:/path/Oolite.AppImage --env <name> --runs 1 --toggle`.

## Check it worked

- The report's desktop matrix has a row for the window manager, with its version.
- The precondition tests pass: they check that the X server came up and that keys and clicks reach it.
- If the matrix shows a failure, compare with `--env openbox` on the same AppImage. A check that passes on openbox and fails on the
  new window manager is a finding about that window manager, which is what the tests are for.

## Worked example: IceWM

WORKED-EXAMPLE-RESULT-WM

---
Last checked against the framework: 2026-12-08.
