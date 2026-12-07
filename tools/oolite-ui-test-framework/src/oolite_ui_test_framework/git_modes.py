"""Every framework file that starts with #! must be committed executable (100755), checked against git's index (#100).

tests/test_script_modes.py checks the files on disk, but a checkout with core.fileMode=false (the repo once lived on NTFS) commits a
script made executable with chmod as 100644 anyway: the disk said executable and git recorded otherwise (#91, and splash_pick.py in
#94). This reads the modes git recorded. CI runs it (.github/workflows/build-all.yaml); locally:

    python3 -m oolite_ui_test_framework.git_modes        (from the repository, with the framework's src/ on PYTHONPATH)

It exits 1 naming each file and the fix, `git update-index --chmod=+x FILE`."""
import subprocess
import sys

FRAMEWORK = "tools/oolite-ui-test-framework/"


def parse_ls_files(out):
    """`git ls-files -s -z` output (bytes) -> [(mode, path)] for regular files."""
    found = []
    for rec in out.split(b"\0"):
        if not rec: continue
        meta, _, path = rec.partition(b"\t")
        mode = meta.split()[0].decode()
        if mode in ("100644", "100755"): found.append((mode, path.decode()))
    return found


def not_executable(entries, starts_with_shebang):
    """Paths recorded as 100644 whose content starts with #!."""
    return sorted(p for mode, p in entries if mode == "100644" and starts_with_shebang(p))


def shebang_in_index(path, run=subprocess.run):
    """Whether the committed (staged) content of `path` starts with #!, read from git, not the disk."""
    p = run(["git", "cat-file", "blob", ":" + path], capture_output=True)
    return p.returncode == 0 and p.stdout[:2] == b"#!"


def main(run=subprocess.run, out=sys.stdout):
    p = run(["git", "ls-files", "-s", "-z", "--", FRAMEWORK], capture_output=True)
    if p.returncode != 0:
        out.write("git_modes: git ls-files failed (run it inside the repository): %s\n" % p.stderr.decode(errors="replace").strip()); return 2
    entries = parse_ls_files(p.stdout)
    if not entries:
        out.write("git_modes: git lists no files under %s: run it from the repository root\n" % FRAMEWORK); return 2
    bad = not_executable(entries, lambda path: shebang_in_index(path, run))
    if not bad:
        out.write("git_modes: every #! file under %s is committed executable (%d files checked)\n" % (FRAMEWORK, len(entries))); return 0
    out.write("These files start with #! but git records them as 100644 (not executable), so running them fails with PermissionError.\n"
              "A checkout with core.fileMode=false commits them that way even after chmod +x. Fix with:\n"
              "    git update-index --chmod=+x %s\n" % " ".join(bad))
    return 1


if __name__ == "__main__":
    sys.exit(main())
