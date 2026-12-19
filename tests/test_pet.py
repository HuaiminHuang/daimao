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

from daimao import pet
from daimao.__main__ import manage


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
        for name in ("呆猫", "我呆呆的猫 V0.4", "呆猫"):
            self.manifest.write_text(json.dumps(dict(manifest, displayName=name)))
            if self.dest.exists():
                with self.assertRaisesRegex(ValueError, "uninstall"):
                    pet.install(self.home, self.assets)
                self.assertTrue(pet.uninstall(self.home))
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
            json.dumps(dict(json.loads(original), displayName="我呆呆的猫 V0.5")),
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

    def test_different_export_requires_explicit_uninstall(self):
        pet.install(self.home, self.assets)
        original = self.sheet.read_bytes()
        self.image.putpixel((40, 40), (90, 80, 70, 255))
        self.image.save(self.sheet, lossless=True)
        with self.assertRaises(ValueError):
            pet.install(self.home, self.assets)
        self.assertEqual((self.dest / self.sheet.name).read_bytes(), original)
        self.assertTrue(pet.uninstall(self.home))
        self.assertTrue(pet.install(self.home, self.assets))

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
