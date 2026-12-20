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

from daimao.adapters import dsh, dsh_desktop

# After onboarding the Desktop configuration editor prints the original
# flow-style insertion as one YAML item, then appends its own settings.
REFORMATTED = b"""- {
    "insert":
      [
        { "id": "daimao-observer", "name": "./dsh-plugin-daimao/index.js" },
        { "id": "daimao-ui", "name": "./dsh-plugin-daimao-ui/index.js" }
      ]
  }
"""
PREFERENCES = b"""- id: ui-chat
  name: "@deepseek-ai/dsh-client-ui-chat"
  config:
    transcriptView: standard
    performanceUsage: detailed
- id: ui-settings
  name: "@deepseek-ai/dsh-client-ui-settings"
  config:
    enabled: true
- id: ui-settings-account
  name: "@deepseek-ai/dsh-client-ui-settings-account"
  config:
    version: 1
    step: done
    usage: detailed
    developerTools: true
    purpose: null
    process: standard
    completion: api-key
"""


class DesktopEntry(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.data = Path(tmp.name)
        self.root = self.data / "daimao/dsh-desktop"
        self.profile = self.root / "home/profiles/desktop"
        self.config = self.profile / "cordis.patch.yml"
        self.entry = self.data / "applications/daimao-dsh-desktop.desktop"
        self.assets = self.data / "art"
        self.source = self.data / "Linux build"
        self.app = self.source / "apps/desktop"
        self.build = self.source / ".dsh-build/linux-check"
        self.dist = self.app / "node_modules/electron/dist"
        self.dist.mkdir(parents=True)
        (self.app / "lib").mkdir()
        (self.app / "lib/main.js").touch()
        (self.app / "package.json").write_text('{"main":"lib/main.js"}')
        (self.build / "desktop-project").mkdir(parents=True)
        (self.build / "desktop-project/desktop-runtime.json").touch()
        self.node = self.build / "primary-runtime/dependencies/node/bin/node"
        self.node.parent.mkdir(parents=True)
        self.node.touch(mode=0o700)
        (self.dist / "chrome-sandbox").touch(mode=0o755)
        (self.dist / "resources").mkdir()
        exe = self.dist / "electron"
        exe.write_text("""#!/usr/bin/python3 -I
import json, os, sys
from pathlib import Path
exe = Path(__file__)
assert not exe.is_symlink() and not (exe.parent / 'chrome-sandbox').exists()
assert exe.parent.stat().st_mode & 0o077 == 0
assert (exe.parent / 'resources').is_symlink()
Path(os.environ['HOME'], 'probe').write_text(json.dumps([sys.argv, dict(os.environ)]))
""")
        exe.chmod(0o700)
        env = patch.dict(os.environ, {
            "HOME": tmp.name, "XDG_DATA_HOME": tmp.name, "PATH": "/usr/bin:/bin",
            "DSH_HOME": "/wrong", "ELECTRON_DISABLE_SANDBOX": "1", "ELECTRON_RUN_AS_NODE": "1",
        }, clear=True)
        env.start()
        self.addCleanup(env.stop)
        payload = dsh._payload

        def fixture(ui, assets):
            files = payload(False, assets)
            if ui:
                files["client.js"] = b"// fixture"
            return files

        for mock in (patch.object(dsh, "_payload", fixture),
                     patch.object(dsh_desktop, "_check_sandbox", return_value=None)):
            mock.start()
            self.addCleanup(mock.stop)

    def manage(self, action):
        return dsh_desktop.manage(action, self.assets, self.source if action == "install" else None)

    def test_install_without_assets_fails_before_creating_a_profile(self):
        with self.assertRaises(ValueError):
            dsh_desktop.manage("install", None, self.source)
        self.assertFalse(self.root.exists())
        self.assertFalse(self.entry.exists())

    def test_cli_launches_the_saved_build_without_requiring_root_again(self):
        from contextlib import redirect_stdout
        from io import StringIO

        from daimao.__main__ import main

        def run(*args):
            with patch.object(sys, "argv", ["daimao", *map(str, args)]), redirect_stdout(StringIO()):
                try:
                    return main()
                except SystemExit as error:
                    return error.code

        self.assertEqual(run("install", "dsh-desktop", "--root", self.source, "--assets", self.assets), 0)
        self.assertTrue(self.entry.is_file())
        self.assertEqual(run("status", "dsh-desktop"), 0)
        self.assertEqual(run("dsh-desktop"), 0)
        argv, env = json.loads((self.data / "probe").read_text())
        self.assertEqual(argv[-1], str(self.app))
        self.assertEqual(env["DSH_HOME"], str(self.root / "home"))
        self.assertEqual(run("uninstall", "dsh-desktop"), 0)
        self.assertFalse(self.config.exists())
        self.assertFalse(self.entry.exists())

    def test_round_trip_only_removes_managed_files(self):
        self.assertFalse(self.manage("status"))
        self.assertFalse(self.root.exists())
        self.assertTrue(self.manage("install"))
        inode = self.entry.stat().st_ino
        self.assertTrue(self.manage("install"))
        self.assertEqual(self.entry.stat().st_ino, inode)
        self.assertTrue(self.manage("status"))
        if shutil.which("desktop-file-validate"):
            subprocess.run(["desktop-file-validate", self.entry], check=True)
        cmd = next(line[5:] for line in self.entry.read_text().splitlines() if line.startswith("Exec="))
        self.assertEqual(shlex.split(cmd), [str(Path(__file__).resolve().parents[1] / "bin/daimao"),
                                           "dsh-desktop"])
        self.assertEqual(json.loads(self.config.read_text()), [{"insert": [
            {"id": "daimao-observer", "name": "./dsh-plugin-daimao/index.js"},
            {"id": "daimao-ui", "name": "./dsh-plugin-daimao-ui/index.js"},
        ]}])
        for ui in (True, False):
            self.assertTrue(dsh.status(self.profile, ui=ui)["installed"])
        session = self.profile / "session"
        settings = self.root / "userData/settings"
        for file in (session, settings):
            file.write_bytes(b"keep")
        self.source.rename(self.data / "gone")
        for _ in range(2):
            self.assertFalse(self.manage("uninstall"))
        for file in (session, settings):
            self.assertEqual(file.read_bytes(), b"keep")
        for file in (self.entry, self.config, self.profile / dsh.DIRECTORY, self.profile / dsh.UI_DIRECTORY):
            self.assertFalse(file.exists())

    def test_launch_private_runtime_and_profile(self):
        self.manage("install")
        dsh_desktop.launch()
        argv, env = json.loads((self.data / "probe").read_text())
        self.assertEqual(argv[1:], ["--enable-sandbox", f"--user-data-dir={self.root}/userData",
                                    str(self.app)])
        self.assertFalse(Path(argv[0]).exists())
        self.assertTrue((self.dist / "electron").exists())
        self.assertEqual(env["DSH_HOME"], str(self.root / "home"))
        self.assertEqual(env["DSH_DESKTOP_USER_DATA_DIR"], str(self.root / "userData"))
        self.assertEqual(env["DSH_DESKTOP_DSH_DIR"], str(self.build / "desktop-project"))
        self.assertEqual(env["DSH_DESKTOP_PRIMARY_RUNTIME_DIR"], str(self.build / "primary-runtime"))
        self.assertEqual(env["CHROME_DEVEL_SANDBOX"], "/opt/google/chrome/chrome-sandbox")
        self.assertNotIn("ELECTRON_DISABLE_SANDBOX", env)
        self.assertNotIn("ELECTRON_RUN_AS_NODE", env)

    def test_cross_device_copy_and_recheck_sandbox_at_launch(self):
        self.manage("install")
        with patch.object(dsh_desktop, "_check_sandbox", side_effect=RuntimeError("unsafe")):
            with self.assertRaises(RuntimeError):
                dsh_desktop.launch()
        self.assertFalse((self.data / "probe").exists())
        with patch.object(Path, "hardlink_to", side_effect=OSError("cross-device")):
            self.assertEqual(dsh_desktop.launch(), 0)
        self.assertTrue((self.data / "probe").exists())
        self.assertFalse(list(self.root.glob(".electron-*")))

    def test_replaced_patch_link_blocks_launch_and_removal(self):
        self.manage("install")
        saved = self.data / "saved"
        self.config.rename(saved)
        self.config.symlink_to(saved)
        with self.assertRaises(RuntimeError):
            dsh_desktop.launch()
        with self.assertRaises(RuntimeError):
            self.manage("uninstall")
        self.assertTrue(self.entry.is_file() and self.config.is_symlink() and saved.is_file())

    def test_refuse_existing_patch_entry_and_links(self):
        self.profile.mkdir(parents=True)
        self.entry.parent.mkdir()
        for path in (self.config, self.entry):
            path.write_text("mine")
            for action in ("install", "uninstall"):
                with self.assertRaises(RuntimeError):
                    self.manage(action)
            self.assertEqual(path.read_text(), "mine")
            path.unlink()
        for path in (self.config, self.entry, self.root / "userData", self.profile / dsh.UI_DIRECTORY):
            path.symlink_to("missing")
            with self.assertRaises(RuntimeError):
                self.manage("install")
            self.assertTrue(path.is_symlink())
            path.unlink()
        self.profile.rmdir()
        self.profile.parent.rmdir()
        self.profile.parent.symlink_to(self.data)
        with self.assertRaises(RuntimeError):
            self.manage("install")
        self.assertFalse((self.data / "desktop").exists())

    def test_preflight_preserves_edits_and_both_plugins(self):
        self.manage("install")
        for file in (self.config, self.entry, self.profile / dsh.UI_DIRECTORY / "client.js"):
            original = file.read_bytes()
            file.write_text("edited")
            for action in ("install", "uninstall", "status"):
                with self.assertRaises(RuntimeError):
                    self.manage(action)
            self.assertEqual(file.read_text(), "edited")
            self.assertTrue(self.config.exists() and self.entry.exists())
            self.assertTrue(dsh.status(self.profile)["installed"])
            file.write_bytes(original)

    def test_restart_and_update_after_desktop_saves_onboarding_preferences(self):
        self.manage("install")
        settings = PREFERENCES + "# 保留注释和选项\n- id: ui-theme\n  config: { preference: dark }\n".encode()
        self.config.write_bytes(REFORMATTED + settings)
        other_files = (self.root / "home/cordis.patch.yml", self.root / "home/.credentials.yaml")
        for path in other_files:
            path.write_bytes(b"keep")
        self.assertTrue(self.manage("status"))
        self.assertEqual(dsh_desktop.launch(), 0)
        self.assertTrue(self.manage("install"))
        self.assertEqual(self.config.read_bytes(), REFORMATTED + settings)
        for _ in range(2):
            self.assertFalse(self.manage("uninstall"))
            self.assertEqual(self.config.read_bytes(), settings)
            self.assertFalse(self.manage("status"))
            self.assertFalse(self.manage("uninstall"))
            self.assertTrue(self.manage("install"))
            self.assertEqual(dsh_desktop.launch(), 0)
            self.assertTrue(self.config.read_bytes().endswith(settings))
            self.assertEqual(self.config.read_bytes().count(b"daimao-observer"), 1)
        for path in other_files:
            self.assertEqual(path.read_bytes(), b"keep")

    def test_reformatted_patch_does_not_allow_plugin_edits_or_ambiguous_settings(self):
        self.manage("install")
        for invalid in (
            REFORMATTED.replace(b"./dsh-plugin-daimao/", b"./elsewhere/") + PREFERENCES,
            REFORMATTED.replace(b'"id": "daimao-ui"', b'"id": "foreign", "id": "daimao-ui"'),
            REFORMATTED + b"- id: daimao-observer\n  disabled: true\n",
            REFORMATTED + b"- insert: [{id: other, name: foreign}]\n",
            REFORMATTED + b"- id: ui-settings\n  config: [",
            REFORMATTED + b"  disabled: true\n",
            REFORMATTED + b"- id: ui-chat\n  config: !!python/object:builtins.list []\n",
        ):
            self.config.write_bytes(invalid)
            for action in ("install", "uninstall", "status"):
                with self.subTest(action=action, invalid=invalid), self.assertRaises(RuntimeError):
                    self.manage(action)
            self.assertEqual(self.config.read_bytes(), invalid)
            self.assertTrue(self.entry.exists())
            self.assertTrue(dsh.status(self.profile)["installed"])

    def test_ambiguous_preferences_block_install_and_restart_without_echoing_values(self):
        self.profile.mkdir(parents=True)
        for installed in (False, True):
            if installed:
                self.config.unlink()
                self.manage("install")
            for tail in (
                b'- id: daimao-ui\n  "id": ui-chat\n',
                b'- {id: daimao-observer, "\\x69d": ui-chat}\n',
                b"- id: ui-chat\n  config: [{key: first, key: second}]\n",
                b"- <<: {id: daimao-ui}\n  id: ui-chat\n",
                b"- id: ui-chat\n  config: &a [*a]\n",
                b"- id: ui-chat\n  config: !!str private-value\n",
                b"- id: ui-chat\n  name: ./dsh-plugin-daimao-ui/index.js\n",
                b"- id: ui-chat\n  config: [\n",
            ):
                raw = (REFORMATTED if installed else b"") + tail + b"  # private-value\n"
                self.config.write_bytes(raw)
                for action in ("status", "install", "uninstall"):
                    with self.subTest(installed=installed, tail=tail, action=action):
                        with self.assertRaises(RuntimeError) as error:
                            self.manage(action)
                        self.assertNotIn("private-value", str(error.exception))
                        self.assertEqual(self.config.read_bytes(), raw)
                        self.assertEqual(self.entry.exists(), installed)
                        for ui in (False, True):
                            self.assertEqual(dsh.status(self.profile, ui=ui)["installed"], installed)

    def test_comments_and_line_endings_survive_reinstall(self):
        self.manage("install")
        settings = "# 主题\r\n\r\n- id: ui-theme\r\n  config: {mode: dark} # keep".encode()
        self.config.write_bytes(REFORMATTED + settings)
        for _ in range(2):
            self.manage("uninstall")
            self.assertEqual(self.config.read_bytes(), settings)
            self.manage("install")
            self.assertTrue(self.config.read_bytes().endswith(settings))

    def test_missing_yaml_explains_dependency_and_preserves_legacy_json(self):
        self.manage("install")
        with patch.dict(sys.modules, {"yaml": None}):
            self.assertTrue(self.manage("status"))
            self.config.write_bytes(REFORMATTED + PREFERENCES)
            with self.assertRaisesRegex(RuntimeError, "PyYAML"):
                self.manage("uninstall")
            self.assertEqual(self.config.read_bytes(), REFORMATTED + PREFERENCES)
            self.assertTrue(self.entry.exists())

    def test_failed_uninstall_restores_entry_plugins_and_receipt(self):
        self.manage("install")
        self.config.write_bytes(REFORMATTED + PREFERENCES)
        before = {p: p.read_bytes() for p in self.data.rglob("*") if p.is_file()}
        rename = Path.rename

        def fail_second_plugin(path, target):
            if path == self.profile / dsh.DIRECTORY:
                raise OSError("read-only")
            return rename(path, target)

        with patch.object(Path, "rename", fail_second_plugin), self.assertRaises(OSError):
            self.manage("uninstall")
        self.assertEqual({p: p.read_bytes() for p in self.data.rglob("*") if p.is_file()}, before)
        self.assertTrue(self.manage("status"))
        self.assertFalse(self.manage("uninstall"))

    def test_disk_full_during_uninstall_needs_no_new_file_writes_to_recover(self):
        self.manage("install")
        self.config.write_bytes(REFORMATTED + PREFERENCES)
        with patch.object(Path, "write_bytes", side_effect=OSError("disk full")), self.assertRaises(OSError):
            self.manage("uninstall")
        self.assertEqual(self.config.read_bytes(), REFORMATTED + PREFERENCES)
        self.assertTrue(self.manage("status"))

    def test_uninstall_rechecks_clean_json_before_removal(self):
        self.manage("install")
        validate = dsh_desktop._preferences

        def save_onboarding(raw, installed):
            result = validate(raw, installed)
            self.config.write_bytes(REFORMATTED + PREFERENCES)
            return result

        with patch.object(dsh_desktop, "_preferences", save_onboarding), self.assertRaises(RuntimeError):
            self.manage("uninstall")
        self.assertEqual(self.config.read_bytes(), REFORMATTED + PREFERENCES)
        self.assertTrue(self.manage("status"))

    def test_first_install_publishes_private_patch(self):
        old = os.umask(0o022)
        try:
            self.manage("install")
        finally:
            os.umask(old)
        self.assertEqual(self.config.stat().st_mode & 0o777, 0o600)

    def test_failed_reinstall_preserves_desktop_preferences(self):
        self.manage("install")
        self.config.write_bytes(REFORMATTED + PREFERENCES)
        self.manage("uninstall")
        with patch.object(dsh_desktop, "_create", side_effect=OSError("disk full")), self.assertRaises(OSError):
            self.manage("install")
        self.assertEqual(self.config.read_bytes(), PREFERENCES)
        self.assertFalse(self.entry.exists())
        self.assertFalse(dsh.status(self.profile)["installed"])
        self.assertFalse(dsh.status(self.profile, ui=True)["installed"])

    def test_failed_ui_install_rolls_back(self):
        payload = dsh._payload

        def fail(ui, assets):
            if ui:
                raise ValueError("atlas")
            return payload(ui, assets)

        with patch.object(dsh, "_payload", fail), self.assertRaises(ValueError):
            self.manage("install")
        self.assertFalse(self.manage("status"))
        self.assertFalse((self.profile / dsh.DIRECTORY).exists())
        self.assertTrue(self.manage("install"))

    def test_missing_build_or_root_never_publishes_entry(self):
        with self.assertRaises(ValueError):
            dsh_desktop.manage("install", self.assets, None)
        self.node.unlink()
        with self.assertRaises(ValueError):
            self.manage("install")
        self.assertFalse(self.entry.exists())


class Sandbox(unittest.TestCase):
    def test_reject_untrusted_helper(self):
        with tempfile.TemporaryDirectory() as tmp:
            helper = Path(tmp) / "sandbox"
            helper.touch(mode=0o755)
            with patch.object(dsh_desktop, "SANDBOX", helper), self.assertRaises(RuntimeError):
                dsh_desktop._check_sandbox()
            if os.getuid():
                helper.chmod(0o4755)
                with patch.object(dsh_desktop, "SANDBOX", helper), self.assertRaises(RuntimeError):
                    dsh_desktop._check_sandbox()
