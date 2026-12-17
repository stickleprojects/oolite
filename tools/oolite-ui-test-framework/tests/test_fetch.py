"""`uitest fetch` (fetch.py, #108): LABEL=SOURCE checked first, then each AppImage downloaded and checked. Offline: a fake API."""
import io
import os
import subprocess
import zipfile

import pytest

from oolite_ui_test_framework import fetch

ELF = b"\x7fELF" + b"\0" * 60


@pytest.mark.parametrize("spec,want", [
    ("rel264=release:1.93.1-264", ("rel264", "release", "OoliteProject/oolite", "1.93.1-264")),
    ("x=release:me/fork@v1", ("x", "release", "me/fork", "v1")),
    ("ci=run:48142991063", ("ci", "run", "here/repo", "48142991063")),
    ("up=run:OoliteProject/oolite@481", ("up", "run", "OoliteProject/oolite", "481")),
    ("q=url:https://example.org/a.AppImage", ("q", "url", None, "https://example.org/a.AppImage")),
])
def test_sources(spec, want):
    assert fetch.parse(spec, {"GITHUB_REPOSITORY": "here/repo"}) == want


def test_a_run_without_github_repository_is_this_fork_s():
    assert fetch.parse("ci=run:1", {})[2] == "stickleprojects/oolite"


@pytest.mark.parametrize("spec,msg", [
    ("release:1", "give LABEL=SOURCE"), ("bad label=release:1", "label 'bad label'"), ("x=run:abc", "run:abc is not a run ID"),
    ("x=url:http://a", "needs an https:// address"), ("x=ftp:z", "is not run:ID, release:TAG or url:"), ("x=release:bad/@t", "is not OWNER/REPO"),
])
def test_bad_sources_say_what_to_give(spec, msg):
    with pytest.raises(fetch.FetchError, match=msg): fetch.parse(spec, {})


def api_for(artifacts=None, assets=None):
    def api(path):
        api.calls.append(path)
        return {"artifacts": artifacts or []} if "/runs/" in path else {"assets": assets or []}
    api.calls = []; return api


def test_a_run_s_artifact_and_a_release_s_plain_deployment_asset_are_found():
    api = api_for(artifacts=[{"name": "other", "expired": False, "id": 1}, {"name": fetch.ARTIFACT, "expired": False, "id": 7}])
    assert fetch.locate("ci", "run", "o/r", "5", api) == ("artifact", "repos/o/r/actions/artifacts/7/zip", "run 5 of o/r",
                                                                    "https://github.com/o/r/actions/runs/5")
    assets = [{"name": n, "browser_download_url": "https://x/" + n} for n in
              ("Oolite-1-quickjs-deployment-x86_64.AppImage", "Oolite-1-deployment-x86_64.AppImage", "src.tar.gz")]
    assert fetch.locate("r", "release", "o/r", "1", api_for(assets=assets)) [:3] == ("url", "https://x/Oolite-1-deployment-x86_64.AppImage", "release 1 of o/r")


def test_a_missing_artifact_or_asset_names_what_is_there():
    with pytest.raises(fetch.FetchError, match=r"no unexpired oolite-linux-appimage-deployment artifact\. It has: logs, oolite-linux-appimage-deployment \(expired\)"):
        fetch.locate("ci", "run", "o/r", "5", api_for(artifacts=[{"name": "logs", "expired": False, "id": 1},
                                                                  {"name": fetch.ARTIFACT, "expired": True, "id": 2}]))
    with pytest.raises(fetch.FetchError, match=r"has 0 plain deployment AppImages \(assets: src.tar.gz\); give the one you want as url:"):
        fetch.locate("r", "release", "o/r", "1", api_for(assets=[{"name": "src.tar.gz", "browser_download_url": "u"}]))


def fake_gh_zip(files):
    def run(cmd, stdout, stderr):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            for n, data in files.items(): z.writestr(n, data)
        stdout.write(buf.getvalue()); return subprocess.CompletedProcess(cmd, 0, None, b"")
    return run


def test_an_artifact_download_must_be_one_appimage_and_is_made_executable(tmp_path):
    app = fetch.download("ci", ("artifact", "repos/o/r/actions/artifacts/7/zip"), str(tmp_path), run=fake_gh_zip({"Oolite.AppImage": ELF}))
    assert app == str(tmp_path / "ci" / "Oolite.AppImage") and os.access(app, os.X_OK)
    with pytest.raises(fetch.FetchError, match="should hold one .AppImage at its top level; it holds: ../evil.AppImage"):
        fetch.download("bad", ("artifact", "z"), str(tmp_path), run=fake_gh_zip({"../evil.AppImage": ELF}))
    with pytest.raises(fetch.FetchError, match="is not an AppImage"):
        fetch.download("text", ("artifact", "z"), str(tmp_path), run=fake_gh_zip({"Oolite.AppImage": b"hello"}))
    with pytest.raises(fetch.FetchError, match="already exists"):
        fetch.download("ci", ("artifact", "z"), str(tmp_path), run=fake_gh_zip({"Oolite.AppImage": ELF}))


def test_a_url_download_is_checked_the_same_way(tmp_path):
    app = fetch.download("q", ("url", "https://x/Oolite-q.AppImage?raw=1"), str(tmp_path), urlopen=lambda u: io.BytesIO(ELF))
    assert app.endswith("q/Oolite-q.AppImage")
    def fail(u): raise OSError("404 Not Found")
    with pytest.raises(fetch.FetchError, match="downloading https://x/b.AppImage failed: 404"):
        fetch.download("b", ("url", "https://x/b.AppImage"), str(tmp_path), urlopen=fail)


def test_the_command_checks_every_source_before_downloading_and_prints_label_path(tmp_path, capsys):
    api = api_for(assets=[{"name": "Oolite-1-deployment-x86_64.AppImage", "browser_download_url": "https://x/O.AppImage"}])
    got = []
    def urlopen(u): got.append(u); return io.BytesIO(ELF)
    with pytest.raises(SystemExit): fetch.main(["a=release:1"], api=api, urlopen=urlopen)   # --out is required
    assert "give --out DIR, or --check" in capsys.readouterr().err
    assert fetch.main(["a=release:1", "b=run:5", "--out", str(tmp_path)], api=api, urlopen=urlopen) == 2
    assert "b: run 5 of" in capsys.readouterr().err and got == []   # b failed its check: nothing was downloaded
    assert fetch.main(["a=release:1", "a=url:https://x/y.AppImage", "--out", str(tmp_path)], api=api) == 2
    assert "two builds have the label a" in capsys.readouterr().err
    assert fetch.main(["a=release:1", "--out", str(tmp_path)], api=api, urlopen=urlopen) == 0
    assert capsys.readouterr().out == "a:%s\n" % (tmp_path / "a" / "O.AppImage")


def test_run_latest_is_the_newest_appimage_built_on_the_branch():
    arts = [{"id": 9, "expired": False, "workflow_run": {"head_branch": "other"}},
            {"id": 8, "expired": True, "workflow_run": {"head_branch": "main"}},
            {"id": 7, "expired": False, "created_at": "2026-12-09T21:46:02Z", "workflow_run": {"head_branch": "main", "id": 41, "head_sha": "641ca669ed1bad3c"}},
            {"id": 6, "expired": False, "workflow_run": {"head_branch": "main"}}]
    api = lambda path: {"artifacts": arts}
    assert fetch.parse("ci=run:latest", {})[3] == "latest"
    assert fetch.locate("ci", "run", "o/r", "latest", api, {"GITHUB_REF_NAME": "main"}) == (
        "artifact", "repos/o/r/actions/artifacts/7/zip", "the newest AppImage built on main: run 41 of o/r, commit 641ca669e, built 2026-12-09 21:46",
        "https://github.com/o/r/actions/runs/41")
    with pytest.raises(fetch.FetchError, match="no unexpired oolite-linux-appimage-deployment artifact was built on gone in o/r"):
        fetch.locate("ci", "run", "o/r", "latest", api, {"GITHUB_REF_NAME": "gone"})


def test_check_downloads_nothing(tmp_path, capsys):
    api = api_for(assets=[{"name": "Oolite-1-deployment-x86_64.AppImage", "browser_download_url": "https://x/O.AppImage"}])
    def never(u): raise AssertionError("downloaded")
    assert fetch.main(["a=release:1", "--check"], api=api, urlopen=never) == 0
    assert capsys.readouterr().out == "a: release 1 of OoliteProject/oolite\n"   # says which build: a "latest" names the run, commit or release it picked


def test_release_latest_is_the_newest_release_pre_releases_included_drafts_not():
    a = lambda tag: {"tag_name": tag, "draft": tag == "draft", "prerelease": True,
                     "assets": [{"name": "Oolite-%s-deployment-x86_64.AppImage" % tag, "browser_download_url": "https://x/" + tag}]}
    api = lambda path: [a("draft"), a("1.93.1-266"), a("1.93.1-265")]
    assert fetch.locate("rel", "release", "o/r", "latest", api) [:3] == ("url", "https://x/1.93.1-266", "release 1.93.1-266 of o/r (the newest)")
    with pytest.raises(fetch.FetchError, match="o/r has no releases"): fetch.locate("rel", "release", "o/r", "latest", lambda p: [])


def test_a_download_says_where_it_came_from_and_a_local_file_has_no_record(tmp_path):
    """#112: the report's Evidence names each AppImage's source; fetch knows it, so it writes it next to the download."""
    app = fetch.download("rel", ("url", "https://x/Oolite-r.AppImage", "release r of o/r", "https://github.com/o/r/releases/tag/r"),
                         str(tmp_path), urlopen=lambda u: io.BytesIO(ELF))
    assert fetch.read_source(app) == {"text": "release r of o/r", "url": "https://github.com/o/r/releases/tag/r"}
    other = fetch.download("old", ("url", "https://x/b.AppImage"), str(tmp_path), urlopen=lambda u: io.BytesIO(ELF))   # no what/page given
    assert fetch.read_source(other) is None
    (tmp_path / "bad.AppImage.source.json").write_text("not json")
    assert fetch.read_source(str(tmp_path / "bad.AppImage")) is None
