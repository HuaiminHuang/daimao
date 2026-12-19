"""Report the poses actually painted in a private Xvfb session. Never send events."""

import json
import os
import select
import sys
import time
from pathlib import Path


def observe(root, bridge):
    home = Path.home()
    if (home != Path.cwd() or home != Path(os.environ["XDG_RUNTIME_DIR"])
            or not Path(os.environ["XAUTHORITY"]).resolve().is_relative_to(home)
            or not home.name.startswith("dm-ui-")):
        raise RuntimeError("Use the DSH client test's isolated session")
    os.environ.update(GDK_BACKEND="x11", GDK_SCALE="1", NO_AT_BRIDGE="1",
                      GIO_USE_VFS="local", GTK_USE_PORTAL="0", GSETTINGS_BACKEND="memory")
    if bridge.is_dir():
        folder = home / ".local/share/daimao"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "gtk").symlink_to(bridge)
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from daimao.assets import Album
    from daimao.desktop import Companion, Gtk  # pyright: ignore[reportAttributeAccessIssue]

    pet = Companion(Album(root), "dsh", 280)
    previous = None

    def paint(clock):
        nonlocal previous
        if pet.frame and pet.window.get_mapped():
            sample = (pet.view.serial, pet.frame.clip, pet.label)
            if previous != sample:
                previous = sample
                print(json.dumps(sample, ensure_ascii=False, separators=(",", ":")), flush=True)

    pet.window.get_frame_clock().connect("after-paint", paint)
    deadline = time.monotonic() + 55
    try:
        while not select.select([sys.stdin], [], [], 0)[0]:
            if pet.failed or time.monotonic() >= deadline:
                raise RuntimeError("GTK playback stopped")
            Gtk.main_iteration_do(True)
    finally:
        pet.close()


if __name__ == "__main__":
    observe(Path(sys.argv[1]), Path(sys.argv[2]))
