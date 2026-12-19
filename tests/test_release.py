import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import daimao
from daimao import assets

ALBUMS = Path(daimao.__file__).parent / "albums"


class ReleaseTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.path = self.root / "manifest.json"
        self.old = json.loads((ALBUMS / "v0.4.json").read_bytes())
        self.new = json.loads((ALBUMS / "v0.5.json").read_bytes())

    def test_release_paths(self):
        self.assertEqual(daimao.__version__, "0.5.0")
        from daimao.release import CURRENT_MANIFEST, LOCAL_ROOT, SERIES

        self.assertEqual(SERIES, "v0.5")
        self.assertEqual(CURRENT_MANIFEST, ALBUMS / "v0.5.json")
        self.assertEqual(LOCAL_ROOT, assets.REPO / "blender/local/v0.5")

    def test_both_contracts_without_blender(self):
        with patch.object(assets, "REPO", self.root):
            for version, data in (("0.4", self.old), ("0.5", self.new)):
                self.path.write_text(json.dumps(data))
                album = assets.Album(self.root)
                self.assertEqual(album.version, version)
                self.assertEqual(album.lengths, {c["name"]: c["frames"] for c in data["clips"]})

    def test_legacy_minimal_manifest(self):
        clips = [{"name": c["name"], "frames": c["frames"]} for c in self.old["clips"]]
        self.path.write_text(json.dumps({"fps": 30, "clips": clips}))
        album = assets.Album(self.root)
        self.assertEqual(album.version, "0.4")
        self.assertEqual((len(album.lengths), sum(album.lengths.values())), (43, 2686))

    def test_strict_versions_types_and_durations(self):
        clips = self.old["clips"]
        first, second, *rest = clips
        for data in (
            *(dict(self.old, version=v) for v in ("0.5", "0.6", None, 0.4, [])),
            dict(self.old, fps=30.0),
            dict(self.old, clips=[dict(first, frames=float(first["frames"])), second, *rest]),
            dict(self.old, clips=clips + [first]),
            dict(self.old, clips=clips[:-1]),
            dict(self.old, clips=[dict(first, frames=first["frames"] - 1),
                                  dict(second, frames=second["frames"] + 1), *rest]),
            dict(self.new, version="0.4"),
            {k: v for k, v in self.new.items() if k != "version"},
            dict(self.new, sequence=[]),
        ):
            self.path.write_text(json.dumps(data))
            with self.subTest(version=data.get("version")), self.assertRaises(ValueError):
                assets.Album(self.root)
        self.path.write_text('{"fps":30,' + json.dumps(self.old)[1:])
        with self.assertRaises(ValueError):
            assets.Album(self.root)

    def test_search_order(self):
        local = self.root / "blender/local/v0.5"
        installed = self.root / "daimao/v0.5"
        with (patch.dict(os.environ, XDG_DATA_HOME=str(self.root), DAIMAO_ASSETS=""),
              patch.object(assets, "REPO", self.root),
              patch.object(assets, "LOCAL_ROOT", local, create=True)):
            local.mkdir(parents=True)
            self.assertEqual(assets.default_root(), local.with_name("v0.4"))
            installed.with_name("v0.4").mkdir(parents=True)
            self.assertEqual(assets.default_root(), installed.with_name("v0.4"))
            (local / "manifest.json").write_text(json.dumps(self.new))
            self.assertEqual(assets.default_root(), local)
            installed.mkdir()
            self.assertEqual(assets.default_root(), installed)
            os.environ["DAIMAO_ASSETS"] = str(self.root)
            self.assertEqual(assets.default_root(), self.root)
