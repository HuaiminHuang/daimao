"""Load motion scripts with the same sibling imports as the Blender launcher."""

import runpy
import sys
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

MOTION = Path(__file__).resolve().parents[2] / "blender/motion"


@contextmanager
def motion_path():
    with patch.object(sys, "path", [str(MOTION), *sys.path]):
        yield


def run_script(path):
    with motion_path():
        return runpy.run_path(str(path))
