import base64
import configparser
import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tests.fixtures_daimao import album, atlas, dsh_sheet


class Commands(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.codex = self.base / "codex home"
        self.dsh = self.base / "助手"
        self.profile = self.dsh / "profiles/web"
        self.profile.mkdir(parents=True)
        self.art = self.base / "画 布"

    def cli(self, *args, ok=True):
        proc = subprocess.run(
            [sys.executable, "-m", "daimao", *args],
            text=True,
            capture_output=True,
            timeout=15,
            env={
                "HOME": str(self.base),
                "PATH": os.environ["PATH"],
                "CODEX_HOME": str(self.codex),
                "DSH_HOME": str(self.dsh),
                "DAIMAO_ASSETS": str(self.art),
            },
        )
        self.assertNotIn("Traceback", proc.stderr)
        self.assertEqual(proc.returncode == 0, ok, proc.stdout + proc.stderr)
        return proc.stdout + proc.stderr

    def test_manage_hooks_without_a_display_or_assets(self):
        self.cli("status", "codex", ok=False)
        self.cli("install", "codex")
        self.assertIn("/hooks", self.cli("status", "codex"))
        hooks = self.codex / "hooks.json"
        self.assertIn("UserPromptSubmit", json.loads(hooks.read_text())["hooks"])
        self.cli("uninstall", "codex")
        self.assertEqual(json.loads(hooks.read_text())["hooks"], {})

    def test_dsh_desktop_requires_its_own_installation_and_a_real_build(self):
        self.assertIn("未登记", self.cli("status", "dsh-desktop", ok=False))
        self.assertIn("--root", self.cli("install", "dsh-desktop", ok=False))
        self.assertIn("构建不完整", self.cli("install", "dsh-desktop", "--root", self.base, ok=False))
        self.assertIn("请先安装", self.cli("dsh-desktop", ok=False))
        self.cli("uninstall", "dsh-desktop")
        self.assertEqual(list(self.profile.iterdir()), [])
        self.assertFalse((self.base / ".local/share/daimao/dsh-desktop").exists())

    def test_local_command_runs_from_another_project_without_importing_it(self):
        entry = Path(__file__).resolve().parents[2] / "bin/daimao"
        self.assertTrue(entry.is_file() and os.access(entry, os.X_OK), "missing Linux command")
        alias = self.base / "呆猫"
        alias.symlink_to(entry)
        (self.base / "daimao.py").write_text("raise RuntimeError('foreign project')")
        (self.base / "json.py").write_text("raise RuntimeError('foreign project')")
        binary = self.base / "print-web"
        binary.write_text('#!/bin/sh\npwd\nprintf \'%s\\n\' "$DSH_HOME" "$@"\n')
        binary.chmod(0o700)
        self.cli("install", "dsh")
        run = subprocess.run(
            [alias, "dsh-web", "--cli", binary, "--dsh-home", self.dsh],
            cwd=self.base,
            text=True,
            capture_output=True,
            timeout=5,
            env={"HOME": str(self.base), "PATH": os.environ["PATH"], "PYTHONPATH": str(self.base)},
        )
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(run.stdout.splitlines()[:4], [str(self.base), str(self.dsh), "web", "--patch"])

    def test_detect_truncated_album_even_when_its_declared_frames_exist(self):
        album(self.art)
        path = self.art / "manifest.json"
        manifest = json.loads(path.read_text())
        manifest["clips"][0]["frames"] = 1
        path.write_text(json.dumps(manifest))
        self.assertIn("manifest.json", self.cli("check", ok=False))

    def test_removing_landing_frames_cannot_be_hidden_by_a_longer_other_clip(self):
        album(self.art)
        path = self.art / "manifest.json"
        manifest = json.loads(path.read_text())
        for row in manifest["clips"]:
            if row["name"] == "DragOut":
                row["frames"] -= 1
            if row["name"] == "Look":
                row["frames"] += 1
        folder = self.art / "frames/Look"
        os.link(folder / "0001.png", folder / "0079.png")
        path.write_text(json.dumps(manifest))
        self.assertIn("manifest.json", self.cli("check", ok=False))

    def test_web_invocation_uses_selected_profile_and_patch_before_web_options(self):
        self.cli("install", "dsh")
        patch = self.profile / "dsh-plugin-daimao/cordis.patch.yml"
        self.assertTrue(patch.is_file())
        self.assertIn(str(patch), self.cli("status", "dsh"))
        cli = self.base / "dsh-bin"
        cli.write_text('#!/bin/sh\nprintf \'%s\\n\' "$DSH_HOME" "$@"\n')
        cli.chmod(0o700)
        result = self.cli("dsh-web", "--cli", str(cli), "--no-open")
        self.assertEqual(
            result.splitlines(),
            [
                str(self.dsh),
                "web",
                "--patch",
                str(patch),
                "--host",
                "127.0.0.1",
                "--port",
                "0",
                "--no-open",
            ],
        )
        self.cli("uninstall", "dsh")
        self.assertFalse(patch.exists())
        self.cli("dsh-web", "--cli", str(cli), ok=False)

    def test_desktop_install_is_reversible_and_rejects_modified_files(self):
        album(self.art)
        target = self.base / ".local/share/applications/daimao.desktop"
        self.cli("install", "desktop")
        link = self.base / ".local/bin/daimao"
        self.assertTrue(link.is_symlink() and os.access(link, os.X_OK))
        self.assertIn("0.6.0", subprocess.check_output([link, "--version"], cwd=self.base, text=True))
        stamp = target.stat().st_mtime_ns
        self.cli("install", "desktop")
        self.assertEqual(target.stat().st_mtime_ns, stamp)
        if shutil.which("desktop-file-validate"):
            subprocess.run(["desktop-file-validate", target], check=True)
        self.cli("status", "desktop")
        self.cli("uninstall", "desktop")
        self.assertFalse(link.is_symlink())
        self.assertFalse(target.exists())
        target.write_text("foreign entry")
        self.cli("uninstall", "desktop", ok=False)
        self.cli("install", "desktop", ok=False)
        self.assertEqual(target.read_text(), "foreign entry")

    def test_desktop_respects_an_existing_user_command(self):
        album(self.art)
        link = self.base / ".local/bin/daimao"
        link.parent.mkdir(parents=True)
        link.write_text("user command")
        self.cli("install", "desktop", ok=False)
        self.assertEqual(link.read_text(), "user command")
        self.assertFalse((self.base / ".local/share/applications/daimao.desktop").exists())

    def test_mini_installs_separately_and_rejects_incomplete_directional_art(self):
        from PIL import Image

        atlas(self.art)
        self.cli("install", "pet")
        original = self.codex / "pets/daimao/spritesheet.webp"
        before = original.read_bytes()
        src = self.art / "codex/daimao-mini"
        src.mkdir()
        (src / "pet.json").write_text(json.dumps({
            "id": "daimao-mini", "spriteVersionNumber": 3,
            "displayName": "我呆呆的猫 V0.4", "spritesheetPath": "spritesheet.webp",
        }))
        image = Image.new("RGBA", (1536, 3536))
        for row in range(17):
            for col in range(8 if row in (9, 10) else 4):
                x, y = col * 192 + 30, row * 208 + 60
                image.paste((70, 60, 55, 255), (x, y, x + 96, y + 108))
        image.save(src / "spritesheet.webp", lossless=True)
        self.assertIn("我呆呆的猫 V0.4", self.cli("install", "mini"))
        path = self.codex / "pets/daimao-mini"
        self.assertEqual((path / "spritesheet.webp").read_bytes(), (src / "spritesheet.webp").read_bytes())
        self.cli("status", "mini")
        self.cli("install", "mini")
        self.cli("uninstall", "mini")
        self.assertFalse(path.exists())
        image.paste(0, (576, 3328, 768, 3536))
        image.save(src / "spritesheet.webp", lossless=True)
        self.cli("install", "mini", ok=False)
        self.assertFalse(path.exists())
        self.assertEqual(original.read_bytes(), before)
        self.cli("status", "pet")

    def test_codex_hd_desktop_action_starts_the_full_frame_player(self):
        album(self.art)
        self.cli("install", "desktop")
        desktop = configparser.ConfigParser(interpolation=None)
        desktop.read(self.base / ".local/share/applications/daimao.desktop")
        actions = desktop["Desktop Entry"]["Actions"].split(";")
        self.assertIn("CodexHD", actions)
        args = shlex.split(desktop["Desktop Action CodexHD"]["Exec"])
        self.assertIn("run", args)
        self.assertEqual(args[args.index("--assets") + 1], str(self.art))
        self.assertEqual(args[args.index("--source") + 1], "codex")
        self.assertEqual(args[args.index("--size") + 1], "280")
        # Validate options and the album without launching a real window.
        self.assertIn("DISPLAY", self.cli(*args[args.index("run"):], ok=False))
        self.assertNotIn("--size", desktop["Desktop Action Codex"]["Exec"])

    def test_settings_action_preserves_source_and_upgrades_known_launcher_only(self):
        album(self.art)
        self.cli("install", "desktop")
        path = self.base / ".local/share/applications/daimao.desktop"
        menu = configparser.ConfigParser(interpolation=None)
        current = path.read_text()
        menu.read_string(current)
        self.assertIn("Settings", menu["Desktop Entry"]["Actions"].split(";"))
        args = shlex.split(menu["Desktop Action Settings"]["Exec"])
        self.assertIn("--settings", args)
        self.assertNotIn("--source", args)
        self.assertNotIn("--size", args)
        self.assertIn("DISPLAY", self.cli(*args[args.index("run"):], ok=False))
        prior = current.split("\n[Desktop Action Settings]")[0].replace("Settings;", "")
        path.write_text(prior)
        self.cli("status", "desktop")
        self.cli("install", "desktop")
        self.assertEqual(path.read_text(), current)
        path.write_text(prior + "\n# personal\n")
        self.cli("install", "desktop", ok=False)
        self.assertTrue(path.read_text().endswith("# personal\n"))

    def test_pre_hd_desktop_entry_can_still_be_uninstalled(self):
        album(self.art)
        self.cli("install", "desktop")
        target = self.base / ".local/share/applications/daimao.desktop"
        # V0.3 used the same format without the last menu action.
        entry = target.read_text().split("\n[Desktop Action CodexHD]")[0].replace("CodexHD;", "").replace("Settings;", "")
        target.write_text(entry)
        self.cli("status", "desktop")
        self.cli("uninstall", "desktop")
        self.assertFalse(target.exists())

    def test_desktop_upgrade_and_rollback_only_for_versioned_siblings(self):
        old = album(self.art / "v0.4")
        new = album(self.art / "v0.6", current=True)
        target = self.base / ".local/share/applications/daimao.desktop"
        self.cli("install", "desktop", "--assets", old)
        prior = target.read_text()
        legacy = prior.split("\n[Desktop Action Settings]")[0].replace("Settings;", "")
        target.write_text(legacy)
        self.cli("install", "desktop", "--assets", new)
        self.assertEqual(target.read_text(), prior.replace("/v0.4", "/v0.6"))
        from daimao.release import CURRENT_MANIFEST

        middle = album(self.art / "v0.5", manifest=CURRENT_MANIFEST.with_name("v0.5.json"))
        self.cli("install", "desktop", "--assets", middle)
        self.assertEqual(target.read_text(), prior.replace("/v0.4", "/v0.5"))
        self.cli("install", "desktop", "--assets", new)
        self.assertEqual(target.read_text(), prior.replace("/v0.4", "/v0.6"))
        self.cli("install", "desktop", "--assets", old)
        self.assertEqual(target.read_text(), prior)
        self.cli("install", "desktop", "--assets", album(self.base / "v0.6", current=True), ok=False)
        self.assertEqual(target.read_text(), prior)
        target.write_text(legacy + "\n# custom\n")
        self.cli("install", "desktop", "--assets", new, ok=False)
        self.assertEqual(target.read_text(), legacy + "\n# custom\n")

    def test_terminal_install_directs_mini_users_to_the_separate_desktop_pack(self):
        atlas(self.art)
        notice = self.cli("install", "pet")
        self.assertIn("/pets", notice)
        self.assertIn("install mini", notice)
        self.assertNotIn("刷新后选择", notice)

    def test_dsh_ui_overlay_is_independent_and_can_be_removed_without_assets(self):
        atlas_path = dsh_sheet(self.art)
        original = self.profile / "cordis.patch.yml"
        original.write_bytes(b"# existing user configuration\n")
        self.cli("install", "dsh-ui")
        ui = self.profile / "dsh-plugin-daimao-ui"
        patch = ui / "cordis.patch.yml"
        self.assertIn(str(patch), self.cli("status", "dsh-ui"))
        self.assertIn(base64.b64encode(atlas_path.read_bytes()), (ui / "client.js").read_bytes())
        binary = self.base / "dsh"
        binary.write_text('#!/bin/sh\nprintf "%s\\n" "$@"\n')
        binary.chmod(0o700)
        args = ("dsh-web", "--cli", str(binary))
        self.assertEqual(self.cli(*args).splitlines()[:4], ["web", "--patch", str(patch), "--host"])
        self.cli("install", "dsh")
        self.cli("install", "dsh-ui")
        self.assertEqual(self.cli(*args).splitlines()[:6], [
            "web", "--patch", str(self.profile / "dsh-plugin-daimao/cordis.patch.yml"),
            "--patch", str(patch), "--host",
        ])
        atlas_path.unlink()
        self.cli("uninstall", "dsh-ui")
        self.assertFalse(ui.exists())
        self.assertIn("dsh-plugin-daimao/", self.cli("status", "dsh"))
        self.assertEqual(original.read_bytes(), b"# existing user configuration\n")

    def test_dsh_ui_refuses_broken_media_and_edited_client(self):
        atlas(self.art)
        self.cli("install", "dsh-ui", ok=False)
        self.assertFalse(list(self.profile.iterdir()), "never fall back to the sparse Codex rows")
        dsh_sheet(self.art, missing=131)
        self.cli("install", "dsh-ui", ok=False)
        sheet = dsh_sheet(self.art)
        data = sheet.read_bytes()
        sheet.write_bytes(data[:100])
        self.cli("install", "dsh-ui", ok=False)
        self.assertFalse(list(self.profile.iterdir()))
        sheet.write_bytes(data)
        self.cli("install", "dsh-ui")
        client = self.profile / "dsh-plugin-daimao-ui/client.js"
        client.write_text("edited")
        self.cli("uninstall", "dsh-ui", ok=False)
        self.cli("dsh-web", "--cli", "/bin/true", ok=False)
        self.assertEqual(client.read_text(), "edited")

    def test_version_and_default_album_ignore_previous_install(self):
        from daimao import assets

        self.assertEqual(self.cli("--version").strip(), "0.6.0")
        local = self.base / "blender/local/v0.6"
        with (patch.dict(os.environ, XDG_DATA_HOME=str(self.base), DAIMAO_ASSETS=""),
              patch.object(assets, "LOCAL_ROOT", local, create=True)):
            (self.base / "daimao/v0.3").mkdir(parents=True)
            local.mkdir(parents=True)
            (local / "manifest.json").touch()
            self.assertEqual(assets.default_root(), local)
            installed = self.base / "daimao/v0.6"
            installed.mkdir()
            self.assertEqual(assets.default_root(), installed)

    def test_check_frames_even_without_a_display(self):
        self.assertIn("manifest.json", self.cli("check", ok=False))
        album(self.art)
        report = self.cli("check")
        self.assertIn("2686 帧", report)
        self.assertIn("43 段", report)
        self.assertIn("30 fps", report)
        (self.art / "frames/SideRun/0007.png").unlink()
        self.assertIn("SideRun/0007.png", self.cli("check", ok=False))

    def test_reject_invalid_assets_or_source_before_opening_a_window(self):
        self.cli("run", "--source", "all", ok=False)
        self.assertIn("manifest.json", self.cli("run", ok=False))
        album(self.art)
        self.assertIn("DISPLAY", self.cli("run", "--play", "Gong", ok=False))
        self.assertIn("DISPLAY", self.cli("run", "--play", "Flutter", ok=False))
        for name in ("FoxtailIdle", "Foxtail"):
            self.assertIn("DISPLAY", self.cli("run", "--play", name, ok=False))
        self.assertIn("invalid choice", self.cli("run", "--play", "Twirl", ok=False))
        self.assertIn("动作不可用", self.cli("run", "--play", "Nibble", ok=False))
        file = self.art / "manifest.json"
        data = json.loads(file.read_text())
        data["clips"][0]["name"] = "../../escape"
        file.write_text(json.dumps(data))
        self.cli("check", ok=False)
        data["clips"][0]["name"] = "Idle"
        data["fps"] = 24
        file.write_text(json.dumps(data))
        self.cli("check", ok=False)

    def test_full_check_decodes_transparency(self):
        album(self.art)
        from PIL import Image

        path = self.art / "frames/Idle/0001.png"
        Image.new("RGBA", (768, 768), "black").save(path)
        self.assertIn("Idle/0001.png", self.cli("check", "--full", ok=False))


if __name__ == "__main__":
    unittest.main()
