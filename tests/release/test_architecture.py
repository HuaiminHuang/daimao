"""Dependency checks that also run in a source archive without Git or Blender."""

import ast
import subprocess
import sys
import tempfile
import unittest
from importlib.util import resolve_name
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SHARED = {"assets", "contracts", "release", "xdg", "__version__"}
CORE = {
    "turn": set(), "idle_draw": set(), "bounce": set(),
    "state": {"turn"},
    "reactions": {"state", "turn"},
    "motion": {"idle_draw", "reactions", "state"},
}


def imports(path):
    package = ".".join(path.parent.relative_to(ROOT).parts)
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            for item in node.names:
                yield node.lineno, item.name
        if isinstance(node, ast.ImportFrom):
            module = resolve_name("." * node.level + (node.module or ""), package)
            for item in node.names:
                yield node.lineno, f"{module}.{item.name}"


class DependencyTests(unittest.TestCase):
    def check_imports(self, paths, allowed):
        errors = []
        for path in paths:
            for line, name in imports(path):
                if not allowed(name):
                    errors.append(f"{path.relative_to(ROOT)}:{line} → {name}")
        self.assertFalse(errors, "\n".join(errors))

    def test_blender_uses_only_shared_album_and_format_definitions(self):
        studio = ROOT / "blender"
        paths = [*studio.glob("*.py"), *(studio / "motion").rglob("*.py")]
        self.check_imports(paths, lambda name: not name.startswith("daimao.") or name.split(".")[1] in SHARED)

    def test_runtime_never_imports_blender_or_test_code(self):
        self.check_imports((ROOT / "daimao").rglob("*.py"),
                           lambda name: name.split(".")[0] not in {"blender", "bpy", "mathutils", "tests"})

    def test_core_and_shared_formats_are_independent_of_ui_and_installers(self):
        package = ROOT / "daimao"
        for path in package.rglob("*.py"):
            module = path.relative_to(package).with_suffix("").parts[0]
            if module not in CORE.keys() | SHARED | {"__init__"}:
                continue
            allowed = SHARED | CORE.get(module, set())
            with self.subTest(module=path.name):
                self.check_imports([path], lambda name, targets=allowed: name.split(".")[0] not in {"gi", "cairo"}
                                   and (not name.startswith("daimao.") or name.split(".")[1] in targets))

    def test_preferences_load_without_graphics_packages(self):
        with tempfile.TemporaryDirectory() as home:
            run = subprocess.run([sys.executable, "-ISB", "-c", """
import sys
sys.path.insert(0, sys.argv[1])
from daimao.preferences import load
print(load({}).mode)
""", str(ROOT)], env={"HOME": home}, capture_output=True, text=True, timeout=5)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(run.stdout.strip(), "random")

    def test_adapters_do_not_depend_on_desktop_or_compatibility_scripts(self):
        for path in (ROOT / "daimao/adapters").rglob("*.py"):
            allowed = SHARED | {"adapters"}
            if path.name == "dsh_sheet.py":
                allowed.add("motion")  # The embedded player compiles the same safe cuts.
            self.check_imports([path], lambda name, targets=allowed: not name.startswith("daimao.")
                               or name.split(".")[1] in targets)

    def test_panel_does_not_import_the_window_or_an_installer(self):
        paths = list((ROOT / "daimao/panel").rglob("*.py"))
        self.assertTrue(paths)
        allowed = SHARED | CORE.keys() | {"preferences", "panel", "thread_index"}
        self.check_imports(paths, lambda name: not name.startswith("daimao.")
                           or name.split(".")[1] in allowed)

    def test_codex_status_needs_no_dsh_gui_or_player(self):
        with tempfile.TemporaryDirectory() as home:
            run = subprocess.run([sys.executable, "-ISB", "-c", """
import runpy, sys
sys.path.insert(0, sys.argv[1])
sys.argv = ['daimao', 'status', 'codex']
try:
    runpy.run_module('daimao', run_name='__main__')
except SystemExit as result:
    if result.code != 1:
        raise
print([m for m in sys.modules if m.startswith(('daimao.adapters.dsh', 'daimao.adapters.pet',
      'daimao.motion', 'daimao.desktop', 'daimao.panel', 'daimao.state'))])
""", str(ROOT)], env={"HOME": home}, capture_output=True, text=True, timeout=5)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("未登记", run.stdout)
        self.assertEqual(run.stdout.splitlines()[-1], "[]")
