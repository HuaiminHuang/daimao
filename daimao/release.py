"""Release paths and the album contracts shipped with the runtime."""

import json
from pathlib import Path

from . import __version__

VERSION = __version__.rsplit(".", 1)[0]
SERIES = f"v{VERSION}"
REPO = Path(__file__).resolve().parents[1]
CURRENT_MANIFEST = Path(__file__).resolve().parent / "albums" / f"{SERIES}.json"
LOCAL_ROOT = REPO / "blender/local" / SERIES
_CONTRACTS = {"0.4": CURRENT_MANIFEST.with_name("v0.4.json"), VERSION: CURRENT_MANIFEST}


def _unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate manifest key")
    return result


def parse_album(text: str) -> tuple[str, dict[str, int]]:
    data = json.loads(text, object_pairs_hook=_unique)
    if not isinstance(data, dict):
        raise ValueError("expected an album manifest")
    version = data.get("version", "0.4")
    if not isinstance(version, str) or version not in _CONTRACTS:
        raise ValueError("unknown album version")
    reference = json.loads(_CONTRACTS[version].read_text(encoding="utf-8"), object_pairs_hook=_unique)
    if (reference.get("version", "0.4") != version
            or type(data.get("fps")) is not int or data["fps"] != reference["fps"]
            or data.get("sequence", reference["sequence"]) != reference["sequence"]):
        raise ValueError("wrong album metadata")
    expected = {row["name"]: row for row in reference["clips"]}
    clips = data.get("clips")
    if not isinstance(clips, list) or len(clips) != len(expected):
        raise ValueError("incomplete clip list")
    lengths = {}
    for row in clips:
        if not isinstance(row, dict) or not isinstance(name := row.get("name"), str):
            raise ValueError("invalid clip name")
        contract = expected.get(name)
        if (not contract or name in lengths or type(row.get("frames")) is not int
                or row["frames"] != contract["frames"]
                or any(row[k] != contract.get(k) for k in ("kind", "file") if k in row)):
            raise ValueError(f"invalid clip: {name}")
        lengths[name] = row["frames"]
    return version, lengths
