import hashlib
from polybot import updater as u


def test_version_compare():
    assert u.is_newer("v0.1.1", "0.1.0") and u.is_newer("0.10.0", "0.9.9")
    assert not u.is_newer("v0.1.0", "0.1.0") and not u.is_newer("garbage", "0.1.0")


def test_pick_asset_and_checksum(tmp_path):
    rel = {"assets": [{"name": "other.zip"}, {"name": "Polybot-Setup.exe", "browser_download_url": "x"}]}
    assert u.pick_asset(rel)["browser_download_url"] == "x" and u.pick_asset({"assets": []}) is None
    f = tmp_path / "a.exe"; f.write_bytes(b"abc")
    good = "sha256:" + hashlib.sha256(b"abc").hexdigest()
    assert u.verify(f, good) and not u.verify(f, "sha256:" + "0" * 64)


def test_source_runs_never_self_update():
    assert u.check_and_apply(relaunch=True) is False


def test_window_and_engine_versions_match():
    import re, pathlib
    from polybot.version import __version__
    cargo = pathlib.Path(__file__).parent.parent.joinpath("shell", "Cargo.toml").read_text()
    assert re.search(r'^version = "(.+)"', cargo, re.M).group(1) == __version__


def test_ignores_other_apps_releases():
    rels = [{"tag_name": "v0.21.0", "assets": [{"name": "CalloutMasterSetup.exe"}]},
            {"tag_name": "v0.30.0", "assets": [{"name": "Polybot-Setup.exe"}]},          # untagged-as-ours
            {"tag_name": "polybot-v0.2.0", "assets": [{"name": "Polybot-Setup.exe"}]},
            {"tag_name": "polybot-v0.3.0", "assets": [{"name": "Polybot-Setup.exe"}]},
            {"tag_name": "polybot-v0.9.0", "draft": True, "assets": [{"name": "Polybot-Setup.exe"}]}]
    assert u.newest_ours(rels)["tag_name"] == "polybot-v0.3.0"
    assert u.is_newer("polybot-v0.3.0", "0.2.0") and u.newest_ours(rels[:1]) is None
