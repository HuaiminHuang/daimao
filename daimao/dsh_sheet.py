"""Build the DSH overlay locally with python3 -m daimao.dsh_sheet."""

from .adapters.dsh_sheet import (
    CELL,
    CLIPS,
    COLUMNS,
    FILE,
    GATE,
    LAYOUTS,
    LIMIT,
    SIZES,
    STILLS,
    export,
    read,
    read_versioned,
    timeline,
)
from .assets import default_root

__all__ = [
    "CELL", "CLIPS", "COLUMNS", "FILE", "GATE", "LAYOUTS", "LIMIT", "SIZES", "STILLS",
    "export", "read", "read_versioned", "timeline",
]

if __name__ == "__main__":
    print(export(default_root()))
