import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from daimao.adapters import dsh


class WebOverlay(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.home = root / "web profile"
        self.home.mkdir()
        self.target = self.home / "dsh-plugin-daimao"
        self.source = root / "fixture"
        self.source.mkdir()
        (self.source / "package.json").write_text('{"name":"dsh-plugin-daimao"}')
        (self.source / "index.js").write_text("throw Error('must not run')")
        (self.source / "cordis.patch.yml").write_text(
            "- insert:\n    - id: daimao-observer\n      name: ./index.js\n"
        )
        self.override = patch.object(dsh, "SOURCE", self.source)
        self.override.start()
        self.addCleanup(self.override.stop)

    def test_round_trip_preserves_profile_and_does_not_reinstall(self):
        config = self.home / "cordis.patch.yml"
        config.write_bytes(b"# keep\r\n- id: existing\r\n")
        lock = self.home / "pnpm-lock.yaml"
        lock.symlink_to("missing")
        before = config.stat()
        self.assertFalse(dsh.status(self.home)["installed"])
        result = dsh.install(self.home)
        self.assertTrue(result["installed"])
        self.assertEqual(result["patch"], str(self.target / "cordis.patch.yml"))
        for file in self.source.iterdir():
            self.assertEqual((self.target / file.name).read_bytes(), file.read_bytes())
        inode = self.target.stat().st_ino
        dsh.install(self.home)
        self.assertEqual(self.target.stat().st_ino, inode)
        self.assertFalse(dsh.uninstall(self.home)["installed"])
        dsh.uninstall(self.home)
        self.assertEqual(set(self.home.iterdir()), {config, lock})
        self.assertEqual(config.stat(), before)
        self.assertEqual(lock.readlink(), Path("missing"))

    def test_protect_foreign_directory_and_dangling_link(self):
        self.target.mkdir()
        for action in dsh.install, dsh.uninstall:
            with self.assertRaises(RuntimeError):
                action(self.home)
        self.target.rmdir()
        self.target.symlink_to("missing")
        for action in dsh.install, dsh.uninstall:
            with self.assertRaises(RuntimeError):
                action(self.home)
        self.assertTrue(self.target.is_symlink())

    def test_preserve_user_edits_links_and_extra_files(self):
        dsh.install(self.home)
        extra = self.target / "notes"
        extra.touch()
        with self.assertRaises(RuntimeError):
            dsh.uninstall(self.home)
        extra.unlink()
        js = self.target / "index.js"
        js.unlink()
        js.symlink_to(self.source / "index.js")
        with self.assertRaises(RuntimeError):
            dsh.uninstall(self.home)
        js.unlink()
        js.write_text("local edits")
        for action in dsh.install, dsh.uninstall:
            with self.assertRaises(RuntimeError):
                action(self.home)
        self.assertEqual(js.read_text(), "local edits")

    def test_missing_source_leaves_no_partial_install(self):
        (self.source / "index.js").unlink()
        with self.assertRaises(OSError):
            dsh.install(self.home)
        self.assertEqual(list(self.home.iterdir()), [])

    def test_do_not_copy_unrelated_files_via_source_links(self):
        js = self.source / "index.js"
        js.unlink()
        js.symlink_to("package.json")
        with self.assertRaises(RuntimeError):
            dsh.install(self.home)
        self.assertEqual(list(self.home.iterdir()), [])

    def test_never_create_missing_profiles_or_follow_profile_links(self):
        missing = self.home / "missing"
        with self.assertRaises(FileNotFoundError):
            dsh.install(missing)
        self.assertFalse(dsh.uninstall(missing)["installed"])
        alias = self.home.parent / "alias"
        alias.symlink_to(self.home)
        with self.assertRaises(OSError):
            dsh.install(alias)
        self.assertFalse(self.target.exists())

    def test_old_version_can_be_removed_after_checkout_changes(self):
        dsh.install(self.home)
        (self.source / "index.js").write_text("new version")
        with self.assertRaises(RuntimeError):
            dsh.install(self.home)
        dsh.uninstall(self.home)
        self.assertFalse(self.target.exists())

    @unittest.skipUnless(os.getenv("DSH_APP_BOOT"), "set DSH_APP_BOOT to built app-boot JS")
    def test_upstream_overlay_loader(self):
        self.check_overlay()

    @unittest.skipUnless(os.getenv("DSH_APP_BOOT"), "set DSH_APP_BOOT to built app-boot JS")
    def test_repository_overlay(self):
        self.override.stop()
        self.check_overlay()

    def check_overlay(self):
        base = self.home / "cordis.yml"
        base.write_text("- id: existing\n  name: test-plugin\n")
        overlay = dsh.install(self.home)["patch"]
        subprocess.run(
            [
                "node",
                "--input-type=module",
                "-e",
                """
            import assert from 'node:assert/strict'
            import { pathToFileURL } from 'node:url'
            const { loadOverlayPatches, renderConfigDump } = await import(pathToFileURL(process.argv[1]))
            const file = process.argv[2]
            const patches = loadOverlayPatches('fixture', file)
            const rows = patches.flatMap(p => p.insert)
            assert.equal(rows.length, 1)
            assert.equal(rows[0].id, 'daimao-observer')
            assert.equal(rows[0].name, new URL('./index.js', pathToFileURL(file)).href)
            const dump = renderConfigDump('fixture', process.argv[3],
                [{label: 'observer', patches}], assert.fail)
            assert.match(dump, /id: existing.*id: daimao-observer/s)
        """,
                os.environ["DSH_APP_BOOT"],
                overlay,
                str(base),
            ],
            check=True,
        )
