"""`uitest fetch LABEL=SOURCE [...] --out DIR`: download the AppImages a run tests, and print `LABEL:PATH` for each (#108).

SOURCE is one of:
  run:[OWNER/REPO@]ID       the deployment AppImage a "Build Oolite package for various platforms" run uploaded
                            (artifact oolite-linux-appimage-deployment; REPO default: $GITHUB_REPOSITORY, else stickleprojects/oolite)
  run:[OWNER/REPO@]latest   the newest such AppImage built on the branch $GITHUB_REF_NAME (default stickleprojects), whichever run
                            made it (a run that changed no game code builds none, #116)
  release:[OWNER/REPO@]TAG  a release's deployment AppImage, *-deployment-x86_64.AppImage, not the QuickJS one (REPO default:
                            OoliteProject/oolite, where the game's releases are published)
  release:[OWNER/REPO@]latest  the newest release, pre-releases included: upstream publishes every 1.93 build as a pre-release,
                            which GitHub's own "latest release" leaves out
  url:https://...           any AppImage on the web, e.g. a release's QuickJS build

LABEL names the build in the report: what it is or its one significant change (rel264, up266, rel264+libdecor-c), never "test" or
"fix". It must be letters, digits and . _ + - . Every source is checked before anything downloads; each download must be an AppImage.
Downloads go through the GitHub API (gh, logged in or $GH_TOKEN), not `gh run download`, which refuses some artifacts with a false
"path traversal" error (#123)."""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile

from . import stages

LABEL = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_.+-]*$")
REPO = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
RELEASES_REPO = "OoliteProject/oolite"
ARTIFACT = "oolite-linux-appimage-deployment"


class FetchError(ValueError):
    """A source that cannot be read or downloaded, with what to do about it."""


def parse(spec, env=None):
    """"LABEL=SOURCE" -> (label, kind, repo, ref): kind run | release | url; repo None for url."""
    env = os.environ if env is None else env
    label, sep, source = spec.partition("=")
    if not sep or not label: raise FetchError("%r: give LABEL=SOURCE, e.g. rel264=release:1.93.1-264" % spec)
    if not LABEL.match(label): raise FetchError("label %r: use letters, digits and . _ + - (e.g. rel264+libdecor-c)" % label)
    kind, sep, ref = source.partition(":")
    if kind == "url":
        if not re.match(r"^https://[^\s]+$", ref): raise FetchError("%s: url: needs an https:// address, not %r" % (label, ref))
        return label, kind, None, ref
    if kind not in ("run", "release") or not ref:
        raise FetchError("%s: %r is not run:ID, release:TAG or url:https://..." % (label, source))
    default = (env.get("GITHUB_REPOSITORY") or "stickleprojects/oolite") if kind == "run" else RELEASES_REPO
    repo, at, ref = ref.rpartition("@") if "@" in ref else (default, "", ref)
    if not REPO.match(repo): raise FetchError("%s: %r is not OWNER/REPO" % (label, repo))
    if kind == "run" and not (ref.isdigit() or ref == "latest"):
        raise FetchError("%s: run:%s is not a run ID or latest: take the ID from the run's URL, .../actions/runs/<ID>" % (label, ref))
    if kind == "release" and not re.match(r"^[A-Za-z0-9._+-]+$", ref): raise FetchError("%s: %r is not a release tag" % (label, ref))
    return label, kind, repo, ref


def gh_json(path, run=subprocess.run):
    r = run(["gh", "api", path], capture_output=True, text=True)
    if r.returncode != 0:
        why = (r.stderr.strip().splitlines() or ["no message"])[-1]
        raise FetchError("%s: %s%s" % (path, why, " (no such run, release or repository?)" if "404" in why else ""))
    import json
    return json.loads(r.stdout)


def locate(label, kind, repo, ref, api=gh_json, env=None):
    """Where the AppImage is and which build that is, for a reader: ("artifact", "repos/OWNER/REPO/actions/artifacts/ID/zip", what, page)
    or ("url", address, what, page). `what` names the run, commit or release a "latest" picked; `page` is its web page (the run, the
    release), which the report's Evidence links (#112). Fails naming what exists."""
    env = os.environ if env is None else env
    if kind == "url": return "url", ref, ref, ref
    if kind == "run" and ref == "latest":
        branch = env.get("GITHUB_REF_NAME") or "stickleprojects"
        arts = api("repos/%s/actions/artifacts?name=%s&per_page=100" % (repo, ARTIFACT))["artifacts"]
        ok = [a for a in arts if not a["expired"] and a.get("workflow_run", {}).get("head_branch") == branch]
        if not ok: raise FetchError("%s: no unexpired %s artifact was built on %s in %s" % (label, ARTIFACT, branch, repo))
        a = ok[0]; wr = a.get("workflow_run", {})   # the API lists the newest first
        what = "the newest AppImage built on %s: run %s of %s, commit %s, built %s" % (
            branch, wr.get("id", "?"), repo, (wr.get("head_sha") or "?")[:9], (a.get("created_at") or "?")[:16].replace("T", " "))
        return "artifact", "repos/%s/actions/artifacts/%s/zip" % (repo, a["id"]), what, "https://github.com/%s/actions/runs/%s" % (repo, wr.get("id", "?"))
    if kind == "run":
        arts = api("repos/%s/actions/runs/%s/artifacts?per_page=100" % (repo, ref))["artifacts"]
        ok = [a for a in arts if a["name"] == ARTIFACT and not a["expired"]]
        if not ok:
            have = ", ".join(a["name"] + (" (expired)" if a["expired"] else "") for a in arts) or "none"
            raise FetchError("%s: run %s of %s has no unexpired %s artifact. It has: %s" % (label, ref, repo, ARTIFACT, have))
        return "artifact", "repos/%s/actions/artifacts/%s/zip" % (repo, ok[0]["id"]), "run %s of %s" % (ref, repo), \
            "https://github.com/%s/actions/runs/%s" % (repo, ref)
    newest = ref == "latest"
    if ref == "latest":
        rels = [r for r in api("repos/%s/releases?per_page=20" % repo) if not r.get("draft")]
        if not rels: raise FetchError("%s: %s has no releases" % (label, repo))
        rel = rels[0]; ref = rel["tag_name"]   # the API lists the newest first
    else:
        rel = api("repos/%s/releases/tags/%s" % (repo, ref))
    assets = [a for a in rel["assets"] if a["name"].endswith("-deployment-x86_64.AppImage") and "quickjs" not in a["name"]]
    if len(assets) != 1:
        raise FetchError("%s: release %s of %s has %d plain deployment AppImages (assets: %s); give the one you want as url:" % (
            label, ref, repo, len(assets), ", ".join(a["name"] for a in rel["assets"]) or "none"))
    return "url", assets[0]["browser_download_url"], "release %s of %s%s" % (ref, repo, " (the newest)" if newest else ""), \
        rel.get("html_url") or "https://github.com/%s/releases/tag/%s" % (repo, ref)


def _from_zip(zpath, dest):
    """The artifact zip must hold one .AppImage at its top level (no folders, no '..'): extract it into dest."""
    with zipfile.ZipFile(zpath) as z:
        names = z.namelist()
        if len(names) != 1 or "/" in names[0] or ".." in names[0] or not names[0].endswith(".AppImage"):
            raise FetchError("the artifact should hold one .AppImage at its top level; it holds: %s" % ", ".join(names))
        z.extract(names[0], dest)
        return os.path.join(dest, names[0])


SOURCE_SUFFIX = ".source.json"   # next to a fetched AppImage: where it came from, which the run records for the report (#112)


def read_source(app):
    """{"text": ..., "url": ...} that `uitest fetch` wrote next to this AppImage, or None (a local file, or an unreadable record)."""
    try:
        with open(app + SOURCE_SUFFIX) as f: v = json.load(f)
    except (OSError, ValueError): return None
    return v if isinstance(v, dict) and v.get("text") else None


def download(label, where, out, run=subprocess.run, urlopen=urllib.request.urlopen):
    """Download into OUT/LABEL/ -> the AppImage's path. It must be an AppImage (ELF); it is made executable, never run here.
    With what and page (where[2:4], from locate), writes APP.source.json saying where it came from."""
    how, ref = where[:2]; dest = os.path.join(out, label)
    if os.path.exists(dest): raise FetchError("%s: %s already exists: remove it or choose another --out" % (label, dest))
    os.makedirs(dest)
    if how == "artifact":
        with tempfile.TemporaryDirectory(dir=out) as tmp:
            zpath = os.path.join(tmp, "a.zip")
            with open(zpath, "wb") as f:
                r = run(["gh", "api", ref], stdout=f, stderr=subprocess.PIPE)
            if r.returncode != 0: raise FetchError("%s: downloading %s failed: %s" % (label, ref, r.stderr.decode(errors="replace").strip()))
            app = _from_zip(zpath, dest)
    else:
        app = os.path.join(dest, os.path.basename(ref.split("?")[0]) or "oolite.AppImage")
        if not app.endswith(".AppImage"): app += ".AppImage"
        try:
            with urlopen(ref) as resp, open(app, "wb") as f: shutil.copyfileobj(resp, f)
        except OSError as e: raise FetchError("%s: downloading %s failed: %s" % (label, ref, e))
    why = stages.appimage_problem(app)
    if why: raise FetchError("%s: %s %s" % (label, app, why))
    os.chmod(app, 0o755)
    if len(where) >= 4:
        with open(app + SOURCE_SUFFIX, "w") as f: json.dump({"text": where[2], "url": where[3]}, f)
    return app


def _located(spec, api):
    try: return locate(*spec, api=api)
    except FetchError as e:
        raise FetchError(str(e) if str(e).startswith(spec[0] + ":") else "%s: %s" % (spec[0], e))


def main(argv, api=gh_json, run=subprocess.run, urlopen=urllib.request.urlopen):
    p = argparse.ArgumentParser(prog="uitest fetch", description="Download the AppImages to test; print LABEL:PATH for each (#108).")
    p.add_argument("builds", nargs="+", metavar="LABEL=SOURCE", help="SOURCE: run:[OWNER/REPO@]ID | release:[OWNER/REPO@]TAG | url:https://...")
    p.add_argument("--out", help="folder for the downloads; each goes in OUT/LABEL/")
    p.add_argument("--check", action="store_true", help="only check that every source exists; download nothing")
    a = p.parse_args(argv)
    if not (a.out or a.check): p.error("give --out DIR, or --check")
    try:
        specs = [parse(b) for b in a.builds]
        labels = [s[0] for s in specs]
        dup = sorted({l for l in labels if labels.count(l) > 1})
        if dup: raise FetchError("two builds have the label %s: each build needs its own" % ", ".join(dup))
        wheres = [_located(s, api) for s in specs]   # every source is checked before anything downloads
        if a.check:
            for (label, *_), (how, ref, what, page) in zip(specs, wheres): print("%s: %s" % (label, what))
            return 0
        os.makedirs(a.out, exist_ok=True)
        for (label, *_), where in zip(specs, wheres):
            print("%s:%s" % (label, download(label, where, a.out, run, urlopen)))
    except FetchError as e:
        print("uitest fetch: %s" % e, file=sys.stderr); return 2
    return 0
