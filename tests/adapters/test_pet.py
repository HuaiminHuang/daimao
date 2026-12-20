import json
import os
import tempfile
import unittest
from argparse import Namespace
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from daimao.__main__ import manage
from daimao.adapters import pet
from daimao.release import CURRENT_MANIFEST


class PetTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.home = self.root / "home"
        self.dest = self.home / "pets/daimao"
        self.assets = self.root / "assets"
        self.source = self.assets / "codex/daimao"
        self.source.mkdir(parents=True)
        self.sheet = self.source / "spritesheet.webp"
        self.manifest = self.source / "pet.json"
        self.manifest.write_text(
            json.dumps(dict(id="daimao", displayName="我呆呆的猫 V0.4", spritesheetPath=self.sheet.name))
        )
        self.image = Image.new("RGBA", (1536, 1872))
        for y in range(9):
            for x in range(8):
                left, top = 192 * x + 64, 208 * y + 72
                self.image.paste((100, 80, 70, 255), (left, top, left + 64, top + 64))
        self.image.save(self.sheet, lossless=True)

    def test_lifecycle(self):
        self.assertFalse(pet.status(self.home))
        self.assertFalse(pet.uninstall(self.home))
        self.assertFalse(self.home.exists())
        self.assertTrue(pet.install(self.home, self.assets))
        for file in (self.sheet, self.manifest):
            self.assertEqual((self.dest / file.name).read_bytes(), file.read_bytes())
        self.assertTrue(pet.status(self.home))
        self.assertFalse(pet.install(self.home, self.assets))
        other = self.dest.parent / "other"
        other.touch()
        self.assertTrue(pet.uninstall(self.home))
        self.assertTrue(other.exists())
        self.assertFalse(self.dest.exists())
        self.assertFalse(pet.status(self.home))
        self.assertFalse(pet.uninstall(self.home))

    def test_upgrade_and_rollback_preserve_selection_and_report_installed_name(self):
        self.home.mkdir()
        config = self.home / "config.toml"
        preference = '[tui]\npet = "custom:daimao"\n'
        config.write_text(preference)
        manifest = json.loads(self.manifest.read_text())
        for name in ("呆猫", "我呆呆的猫 V0.4", "我呆呆的猫 V0.5", "我呆呆的猫 V0.6", "呆猫"):
            self.manifest.write_text(json.dumps(dict(manifest, displayName=name)))
            self.assertTrue(pet.install(self.home, self.assets))
            self.assertTrue(pet.status(self.home))
            output = StringIO()
            with patch.dict(os.environ, CODEX_HOME=str(self.home)), redirect_stdout(output):
                self.assertEqual(manage(Namespace(action="status", target="pet")), 0)
            self.assertIn(f"「{name}」", output.getvalue())
            self.assertEqual(config.read_text(), preference)

    def test_switching_to_known_legacy_name_without_receipt_is_protected(self):
        pet.install(self.home, self.assets)
        manifest = json.loads(self.manifest.read_text())
        (self.dest / "pet.json").write_text(json.dumps(dict(manifest, displayName="呆猫")))
        self.assert_protected()

    def assert_protected(self):
        def snapshot():
            return {p.name: p.read_bytes() for p in self.dest.iterdir()}

        before = snapshot()
        self.assertFalse(pet.status(self.home))
        with self.assertRaises((ValueError, OSError)):
            pet.install(self.home, self.assets)
        with self.assertRaises((ValueError, OSError)):
            pet.uninstall(self.home)
        self.assertEqual(snapshot(), before)

    def test_unmanaged_even_if_identical(self):
        self.dest.mkdir(parents=True)
        self.assert_protected()
        for file in (self.sheet, self.manifest):
            (self.dest / file.name).write_bytes(file.read_bytes())
        self.assert_protected()

    def test_extra_missing_or_modified_files_protect_entire_directory(self):
        pet.install(self.home, self.assets)
        extra = self.dest / "notes"
        extra.touch()
        self.assert_protected()
        extra.unlink()
        for file in self.dest.iterdir():
            original = file.read_bytes()
            file.write_bytes(original + b" ")
            self.assert_protected()
            file.unlink()
            self.assert_protected()
            file.write_bytes(original)

    def test_symlinks_in_source_and_destination_paths(self):
        for path in (self.assets, self.source.parent, self.source, self.manifest, self.sheet):
            real = path.rename(self.root / "real")
            path.symlink_to(real)
            with self.assertRaises((ValueError, OSError)):
                pet.install(self.home, self.assets)
            self.assertFalse(self.dest.exists())
            path.unlink()
            real.rename(path)
        pet.install(self.home, self.assets)
        for path in (self.home, self.dest.parent, self.dest, *self.dest.iterdir()):
            real = path.rename(self.root / "real")
            path.symlink_to(real)
            self.assert_protected()
            self.assertTrue(path.is_symlink())
            path.unlink()
            real.rename(path)

    def assert_invalid(self):
        with self.assertRaises(ValueError):
            pet.install(self.home, self.assets)
        self.assertFalse(self.home.exists())

    def test_manifest_must_describe_exported_pet(self):
        original = self.manifest.read_text()
        for text in (
            "{",
            original.replace("daimao", "other"),
            json.dumps(dict(json.loads(original), displayName="我呆呆的猫 V0.7")),
            '{"extra":true,' + original[1:],
            original.replace("spritesheet.webp", "../spritesheet.webp"),
            '{"id":"other",' + original[1:],
        ):
            with self.subTest(text=text):
                self.manifest.write_text(text)
                self.assert_invalid()

    def test_reject_invalid_sheet_before_installation(self):
        original = self.sheet.read_bytes()
        for blob in (original[:-6], original + b"junk", b"broken"):
            with self.subTest(length=len(blob)):
                self.sheet.write_bytes(blob)
                self.assert_invalid()
        self.image.save(self.sheet, format="PNG")
        self.assert_invalid()
        for image in (
            self.image.resize((192, 208)),
            self.image.convert("RGB"),
            Image.new("RGBA", self.image.size),
        ):
            image.save(self.sheet, lossless=True)
            self.assert_invalid()
        self.image.paste((0, 0, 0, 0), (7 * 192, 208, 1536, 416))
        self.image.save(self.sheet, lossless=True)
        self.assert_invalid()

    def test_same_version_refresh(self):
        pet.install(self.home, self.assets)
        original = self.sheet.read_bytes()
        self.image.putpixel((40, 40), (90, 80, 70, 255))
        self.image.save(self.sheet, lossless=True)
        self.assertTrue(pet.install(self.home, self.assets))
        self.assertNotEqual(self.sheet.read_bytes(), original)
        self.assertEqual((self.dest / self.sheet.name).read_bytes(), self.sheet.read_bytes())
        self.assertFalse(pet.install(self.home, self.assets))

    def test_mini_upgrade_is_independent(self):
        self.assertEqual(pet.MANIFEST["displayName"], "我呆呆的猫 V0.6")
        self.assertEqual(pet.MINI_MANIFEST["displayName"], "我呆呆的猫 V0.6")
        pet.install(self.home, self.assets)
        mini = self.source.with_name("daimao-mini")
        mini.mkdir()
        image = Image.new("RGBA", (1536, 3536))
        for row in range(17):
            for col in range(8 if row in (9, 10) else 4):
                image.putpixel((192 * col, 208 * row), (100, 80, 70, 255))
        image.save(mini / pet.SHEET, lossless=True)
        for name in ("我呆呆的猫 V0.4", "我呆呆的猫 V0.5", "我呆呆的猫 V0.6"):
            (mini / "pet.json").write_text(json.dumps(dict(pet.MINI_MANIFEST, displayName=name)))
            self.assertTrue(pet.install(self.home, self.assets, mini=True))
            self.assertEqual(pet.installed_name(self.home, mini=True), name)
            self.assertEqual(pet.installed_name(self.home), "我呆呆的猫 V0.4")
        (mini / "pet.json").write_text(json.dumps(dict(pet.MINI_MANIFEST, spriteVersionNumber=3.0)))
        with self.assertRaises(ValueError):
            pet.install(self.home, self.assets, mini=True)

    def test_old_album_cannot_supply_new_label(self):
        self.manifest.write_text(json.dumps(dict(pet.MANIFEST, displayName="我呆呆的猫 V0.6")))
        old = CURRENT_MANIFEST.with_name("v0.4.json")
        (self.assets / "manifest.json").write_bytes(old.read_bytes())
        self.assert_invalid()

    def test_current_album_rejects_stale_export(self):
        current = CURRENT_MANIFEST.with_name("v0.6.json")
        (self.assets / "manifest.json").write_bytes(current.read_bytes())
        self.assert_invalid()
        self.manifest.write_text(json.dumps(pet.MANIFEST))
        self.assertTrue(pet.install(self.home, self.assets))

    def test_hard_linked_bundle_cannot_be_updated(self):
        pet.install(self.home, self.assets)
        self.manifest.write_text(json.dumps(pet.MANIFEST))
        os.link(self.dest / pet.SHEET, self.root / "copy")
        self.assert_protected()

    def test_failed_publish_keeps_original_bundle(self):
        pet.install(self.home, self.assets)
        self.manifest.write_text(json.dumps(pet.LEGACY_MANIFEST))
        before = self.dest.stat()
        with patch.object(pet, "_rename", side_effect=OSError("publish failed"), create=True):
            with self.assertRaisesRegex(OSError, "publish failed"):
                pet.install(self.home, self.assets)
        self.assertTrue(os.path.samestat(before, self.dest.stat()))
        self.assertEqual(pet.installed_name(self.home), "我呆呆的猫 V0.4")
        self.assertEqual(list(self.dest.parent.iterdir()), [self.dest])

    def test_edit_during_staging_cancels_update(self):
        pet.install(self.home, self.assets)
        self.manifest.write_text(json.dumps(pet.LEGACY_MANIFEST))
        original = pet._create

        def edit(*args):
            result = original(*args)
            (self.dest / "notes").write_text("mine")
            return result

        with patch.object(pet, "_create", edit), self.assertRaises(ValueError):
            pet.install(self.home, self.assets)
        self.assertEqual((self.dest / "notes").read_text(), "mine")

    def test_failed_first_write_leaves_no_target(self):
        original = pet._create

        def fail(*args):
            original(*args)
            raise OSError("write failed")

        with patch.object(pet, "_create", fail), self.assertRaisesRegex(OSError, "write failed"):
            pet.install(self.home, self.assets)
        self.assertEqual(list(self.dest.parent.iterdir()), [])

    def test_changed_destination_at_exchange_is_restored(self):
        pet.install(self.home, self.assets)
        self.manifest.write_text(json.dumps(pet.LEGACY_MANIFEST))
        rename = pet._rename
        moved = self.root / "moved"

        def swap(*args):
            if not moved.exists():
                self.dest.rename(moved)
                self.dest.mkdir()
                (self.dest / "notes").write_text("mine")
            rename(*args)

        with patch.object(pet, "_rename", swap), self.assertRaises(ValueError):
            pet.install(self.home, self.assets)
        self.assertTrue(moved.exists())
        self.assertEqual((self.dest / "notes").read_text(), "mine")

    def test_edit_during_image_validation_cancels_uninstall(self):
        pet.install(self.home, self.assets)
        manifest = self.dest / "pet.json"
        open_image = Image.open

        def edit_and_decode(*args, **kwargs):
            manifest.write_bytes(b"user edit")
            return open_image(*args, **kwargs)

        with patch.object(Image, "open", edit_and_decode):
            with self.assertRaises(ValueError):
                pet.uninstall(self.home)
        self.assertEqual(manifest.read_bytes(), b"user edit")
        self.assertTrue((self.dest / self.sheet.name).exists())
